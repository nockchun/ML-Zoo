"""FrozenLake-v1 | Solved DQN
11번 표준 DQN에서 탐험과 경험 메모리만 바꾼다. 신경망과 목표값·손실 계산은 11번과 같다.
달라진 곳은 [13 변경] 또는 [13 추가]로 표시한다.
"""

import gymnasium as gym
import numpy as np
import random
import torch
from torch import nn
from torch.optim import Adam
from collections import deque
from pathlib import Path
import matplotlib.pyplot as plt
from copy import deepcopy


# ── 학습 설정 ──────────────────────────────────────────────
gamma = 0.99               # 할인율 γ. 다음 상태의 가치를 99% 반영
eps = 1.0                  # 처음에는 항상 무작위로 행동
eps_decay = 0.998          # [13 변경] 0.999 → 0.998. 한 스텝마다 ε에 곱하는 값. 탐험을 더 일찍 줄인다.
eps_min = 0.05             # [13 변경] 값은 같다. 아래 성공 기준을 채우기 전까지만 최소 5%로 유지
solve_window = 20          # [13 추가] 최근 20개 에피소드를 보고
solve_count = 18           # [13 추가] 그중 18번 이상 성공했으면 탐험을 끈다(ε = 0).
replay_memory_siz = 10000  # [13 변경] 2,000 → 10,000. 초반의 다양한 경험을 더 오래 남긴다.
batch_siz = 64             # 한 번 학습할 때 뽑는 경험의 수
n_episode = 500            # 성공 여부와 관계없이 500회 모두 학습
seed = 42                  # 세 실습에서 같은 초기 가중치와 난수 시퀀스로 시작한다.
sync_interval = 100        # 에피소드가 아니라 가중치 갱신 횟수를 기준으로 센다.


# ── 1. 행동가치 근사 ───────────────────────────────────────
def build_network():
    """현재 칸을 입력받아 네 방향의 Q값을 출력한다."""
    # 입력은 FlattenObservation이 만든 원-핫 벡터, 출력은 [Qθ(s, 0), Qθ(s, 1), Qθ(s, 2), Qθ(s, 3)]이다.
    # 행동 번호는 0 왼쪽, 1 아래쪽, 2 오른쪽, 3 위쪽이다.
    mlp = nn.Sequential(
        nn.Linear(s_dim, 32),
        nn.ReLU(),          # ReLU(x) = max(0, x)
        nn.Linear(32, 32),
        nn.ReLU(),
        nn.Linear(32, a_dim)
    )
    return mlp


def predict_q(states):
    """여러 상태의 Q값을 계산한다. 이때는 가중치를 갱신하지 않는다."""
    # 입력 (상태 수, 16) → 출력 (상태 수, 4)
    with torch.no_grad():
        return model(torch.as_tensor(states, dtype=torch.float32)).numpy()


# ── 2. 행동 선택 ───────────────────────────────────────────
def greedy_select(x):
    """Q값이 가장 큰 행동의 번호를 반환한다."""
    # â ∈ argmax_a Qθ(s, a). 최댓값이 여러 개일 때만 그중 무작위로 선택한다.
    return np.random.choice(np.argwhere(x == np.max(x)).flatten())


def epsilon_greedy_select(y_, eps):
    """ε-greedy 정책으로 환경에서 실제로 실행할 행동을 고른다."""
    if np.random.random() < eps:
        # 확률 ε로 모든 행동 중 하나를 뽑는다. 최댓값을 가진 행동도 포함된다.
        return np.random.randint(0, a_dim)
    else:
        # 확률 1−ε로 현재 가장 좋다고 추정한 행동을 고른다.
        return greedy_select(y_)


def decay_epsilon(eps):
    """한 스텝이 끝날 때마다 무작위 선택 확률을 조금씩 줄인다."""
    eps = max(eps_min, eps * eps_decay)  # 11번과 같은 계산
    # [13 추가] ε이 5%까지 줄었고 최근 성적도 좋으면 탐험을 끄고 배운 정책만 실행한다.
    # 성적이 기준보다 떨어지면 max(0.05, 0)에 의해 ε이 5%로 돌아와 다시 탐험한다.
    if eps == eps_min and sum(epi_scores[-solve_window:]) >= solve_count:
        return 0.0
    return eps


# ── 3. 경험 저장과 재현 (Experience Replay) ────────────────
def store_experience(s, a, r, s_next, terminated):
    """경험 한 개를 저장한다. 메모리가 가득 차면 가장 오래된 경험이 빠진다."""
    R.append((s, a, r, s_next, terminated))


def sample_mini_batch():
    """연속된 경험끼리의 상관을 줄이기 위해 과거 경험 64개를 무작위로 뽑는다."""
    mini_batch = random.sample(R, batch_siz)
    # 같은 인덱스 i의 s, a, r, s_next, terminated는 모두 한 번의 경험에 속한다.
    s = np.asarray([sample[0] for sample in mini_batch])
    a = [sample[1] for sample in mini_batch]
    r = [sample[2] for sample in mini_batch]
    s_next = np.asarray([sample[3] for sample in mini_batch])
    terminated = [sample[4] for sample in mini_batch]

    return s, a, r, s_next, terminated


# ── 4. Q-learning의 목표값과 신경망 학습 ──────────────────
@torch.no_grad()
def next_state_value(s_next):
    """[표준 DQN] 타깃 모델이 다음 행동을 고르고 그 가치까지 평가한다."""
    # 예를 들어 타깃 출력이 [0.55, 0.95, 0.80, 0.65]이면 아래쪽(1)의 값 0.95를 쓴다.
    # 같은 경험이라면 다음 동기화 전까지 이 값이 유지되어 목표가 자주 바뀌지 않는다.
    target_q = target_model(torch.as_tensor(s_next, dtype=torch.float32))
    return target_q.amax(dim=1).numpy()  # 각 행에서 max_b Qθ⁻(s′, b)


def calculate_targets(Y, a, r, next_q, terminated):
    """실행한 행동 a의 칸만 TD 목표값으로 교체한다."""
    # Y.shape은 (64, 4), next_q.shape은 (64,). a, r, terminated는 길이 64인 리스트이고, terminated의 값은 True/False이다.
    # a[i]는 환경에서 실제 실행한 행동이다. 다음 상태의 행동과 구분한다.
    for i in range(batch_siz):
        if terminated[i]:
            Y[i, a[i]] = r[i]  # 목표 도착 1, 구멍 추락 0. 이후 보상은 없다.
        else:
            # y = r + γ max_b Qθ⁻(s′, b)
            Y[i, a[i]] = r[i] + gamma * next_q[i]
    return Y


def update_network(X, Y):
    """목표값과 예측값 사이의 평균제곱오차를 줄이도록 Adam으로 한 번 갱신한다."""
    optimizer.zero_grad()  # 이전 학습에서 계산한 기울기를 지운다.

    # 이번에는 역전파에 필요한 계산 과정을 기록하며 다시 예측한다.
    Y_pred = model(torch.as_tensor(X, dtype=torch.float32))
    # TD 오차 δ = y − Qθ(s, a). 선택하지 않은 행동은 목표와 예측이 같아 오차가 0이다.
    # MSE는 출력 전체에 대해 평균을 낸다. L = Σᵢ δᵢ² / (batch_siz × a_dim)
    loss = loss_fn(Y_pred, torch.as_tensor(Y, dtype=torch.float32))
    loss.backward()   # 역전파로 손실의 기울기 ∇θL을 계산한다.
    optimizer.step()  # Adam이 기울기를 이용해 θ를 갱신한다.


def model_learning():
    """경험을 뽑아 TD 목표값을 만들고 신경망을 한 번 학습한다."""
    s, a, r, s_next, terminated = sample_mini_batch()
    X = s

    # s/s_next.shape은 (64, 16): 상태 64개 × 각 상태의 원-핫 벡터 길이 16. 64는 batch_siz이다.
    # Y.shape은 (64, 4): 상태 64개 × 각 상태에서 네 행동의 Q값
    # Y[i, a]는 i번째 상태에서 행동 a의 Q값이다.
    Y = predict_q(s)               # 현재 상태의 네 Q값은 세 방식 모두 온라인 모델로 예측한다.
    next_q = next_state_value(s_next)  # [비교] 다음 상태에서 가져올 값이 달라지는 부분(θ⁻)
    # Y.shape은 (64, 4), next_q.shape은 (64,). a, r, terminated는 길이 64인 리스트이고, terminated의 값은 True/False이다.
    Y = calculate_targets(Y, a, r, next_q, terminated)
    update_network(X, Y)


def sync_target_model(updates):
    """표준 DQN과 Double DQN 모두 100번 학습할 때마다 온라인 가중치를 타깃에 복사한다."""
    # 역전파로 학습하는 모델은 온라인 모델뿐이다. 타깃은 복사할 때만 바뀐다.
    if updates % sync_interval == 0:
        target_model.load_state_dict(model.state_dict())  # θ⁻ ← θ


# ── 5. 학습 결과 처리 ─────────────────────────────────────
def save_model(model):
    """현재 파이썬 파일 아래의 model 폴더에 신경망 가중치를 저장한다."""
    model_dir = Path(__file__).resolve().parent / 'model'
    model_dir.mkdir(exist_ok=True)
    torch.save(model.state_dict(), model_dir / '04_frozenlake_improved_dqn.pth')  # [13 변경] 저장 파일명


def plot_scores(epi_scores):
    """FrozenLake는 목표에 도착한 마지막 스텝에서만 보상 1을 받는다."""
    plt.plot(range(1, len(epi_scores) + 1), epi_scores)
    plt.title('Improved DQN scores for FrozenLake-v1')  # [13 변경] 그래프 제목
    plt.ylabel('Goal reached (1 = success, 0 = failure)')
    plt.xlabel('Episode')
    plt.grid()
    plt.show()


# ── 학습 실행 ──────────────────────────────────────────────
random.seed(seed)
np.random.seed(seed)
torch.manual_seed(seed)
torch.set_num_threads(1)

# 0~15의 칸 번호를 현재 칸만 1인 길이 16의 벡터로 변환한다. : State 를 One-hot encoding으로 표현.
env = gym.wrappers.FlattenObservation(gym.make('FrozenLake-v1', is_slippery=False))
s_dim = env.observation_space.shape[0]
a_dim = env.action_space.n

model = build_network()  # 온라인 모델 θ
# 가중치가 독립적인 복사본을 만든다. eval()은 추론 모드 설정이고, 복사는 deepcopy가 한다.
target_model = deepcopy(model).eval() # 타깃 모델 θ⁻
updates = 0
loss_fn = nn.MSELoss()
optimizer = Adam(model.parameters(), lr=0.001, eps=1e-7)  # Adam의 eps는 수치 안정화용
R = deque(maxlen=replay_memory_siz)
epi_scores = []

for i in range(n_episode):
    s, info = env.reset(seed=seed if i == 0 else None)  # 새 에피소드를 시작한다. 신경망과 경험 메모리는 유지한다.
    episode_score = 0

    while True:
        # ① 실제 행동은 세 방식 모두 온라인 모델과 ε-greedy로 정한다.
        y_ = predict_q(s.reshape([1, s_dim]))[0]
        a = epsilon_greedy_select(y_, eps)

        # ② 경험 저장
        s_next, r, terminated, truncated, info = env.step(a)
        store_experience(s, a, r, s_next, terminated)

        # ③ 경험이 193개 쌓인 시점부터 매 스텝 한 번 학습한다.
        if len(R) > batch_siz * 3:
            model_learning()
            updates += 1
            sync_target_model(updates)

        # ④ 상태를 바꾸고 다음 행동의 탐험 확률을 낮춘다.
        s = s_next
        episode_score += r
        eps = decay_epsilon(eps)

        # ⑤ 시간 제한만 걸리면 반복문은 끝내되 TD 목표에는 다음 상태의 가치를 포함한다.
        if terminated or truncated:
            epi_scores.append(episode_score)
            break

    print(i + 1, '번째 에피소드의 목표 도착 여부:', epi_scores[i])

save_model(model)
env.close()
plot_scores(epi_scores)