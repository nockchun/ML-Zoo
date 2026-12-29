"""CartPole-v1 | 수렴하는 DQN + 우선순위 경험 재생 (PER)
19번의 신경망, 학습률 조절, 탐험, 목표값 계산, 타깃 갱신을 그대로 유지하고 경험을 뽑는 방법만 바꾼다.
19번에서 고친 부분은 [20_6 변경], 새로 넣은 부분은 [20_6 추가]로 표시한다. 표시가 없으면 19번과 같다.

[20_6 변경] 예측이 많이 틀린(TD 오차가 큰) 경험을 더 자주 뽑고, 자주 뽑힌 만큼 손실에는 작게 반영한다.
논문: Prioritized Experience Replay (ICLR 2016). https://arxiv.org/abs/1511.05952
논문은 빠른 계산을 위해 합 트리(sum tree)를 쓴다. 여기서는 이해하기 쉽게 누적합을 쓴다. 뽑히는 확률은 같다.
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
lr_max = 0.001             # 가장 못할 때의 학습률. 14번이 끝까지 쓰던 값과 같다.
lr_min_ratio = 0.001       # 최근 20회가 모두 500점이면 학습률을 lr_max의 0.1%까지 낮춘다. 0은 아니다.
per_alpha = 0.6            # [20_6 추가] 오차를 얼마나 중요하게 볼지. 0이면 19번처럼 무작위이다.
per_beta_start = 0.4       # [20_6 추가] 보정의 세기. 학습이 끝날 때 1(완전 보정)이 되도록 키운다.
temperature = 1.0          # ε 대신 쓰는 온도 T. 두 Q값의 차이가 T보다 훨씬 크면 거의 항상 좋은 행동을 고른다.
solve_window = 20          # 최근 20개 에피소드를 보고
solve_count = 18           # 그중 18번 이상 성공했으면 탐험을 끈다.
solve_score = 500         # CartPole에서는 에피소드 누적 보상 500점 이상을 성공으로 센다.
replay_memory_siz = 10000  # 최근 경험을 최대 10,000개 보관해 다양한 경험을 더 오래 남긴다.
batch_siz = 64             # 한 번 학습할 때 뽑는 경험의 수
n_episode = 500            # 성공 여부와 관계없이 500회 모두 학습
seed = 42                  # 세 실습에서 같은 초기 가중치와 난수 시퀀스로 시작한다.
tau = 0.01                 # 가중치를 갱신할 때마다 온라인 가중치를 타깃에 1%씩 섞는다.


# ── 1. 행동가치 근사 ───────────────────────────────────────
def build_network():
    """연속값 4개로 이루어진 상태를 입력받아 두 행동의 Q값을 출력한다."""
    # 입력은 [카트 위치, 카트 속도, 막대 각도, 막대 각속도], 출력은 [Qθ(s, 0), Qθ(s, 1)]이다.
    # 행동 번호는 0 왼쪽으로 밀기, 1 오른쪽으로 밀기이다.
    # 아래 s_dim/a_dim은 환경에서 자동으로 읽어 4/2가 된다. 은닉층 32→32는 유지한다.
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
    # 입력 (상태 수, 4) → 출력 (상태 수, 2)
    with torch.no_grad():
        return model(torch.as_tensor(states, dtype=torch.float32)).numpy()


# ── 2. 행동 선택 ───────────────────────────────────────────
def greedy_select(x):
    """Q값이 가장 큰 행동의 번호를 반환한다."""
    # â ∈ argmax_a Qθ(s, a). 최댓값이 여러 개일 때만 그중 무작위로 선택한다.
    return np.random.choice(np.argwhere(x == np.max(x)).flatten())


def softmax_select(y_, solved):
    """epsilon_greedy_select를 대신한다. Q값의 차이에 따라 행동 확률을 정한다."""
    if solved:
        return greedy_select(y_)  # 성공 기준을 채운 동안에는 14번처럼 탐험하지 않는다.

    # π(a|s) = exp(Qθ(s, a) / T) / Σ_b exp(Qθ(s, b) / T)
    # Q값이 [50.0, 50.1]이면 약 48:52로 탐험하고, [50, 60]이면 오른쪽(1)을 99.99% 이상 고른다.
    z = (y_ - np.max(y_)).astype(np.float64) / temperature  # 최댓값을 빼도 확률은 같고, exp가 너무 커지지 않는다.
    p = np.exp(z) / np.sum(np.exp(z))
    return np.random.choice(a_dim, p=p)


def is_solved():
    """decay_epsilon을 대신한다. 최근 성적이 성공 기준을 채웠는지 확인한다."""
    # 누적 보상 자체를 더하지 않고, 최근 20회 중 500점 이상인 에피소드의 수를 센다.
    # 성적이 기준보다 떨어지면 False가 되어 다시 탐험한다.
    return sum(score >= solve_score for score in epi_scores[-solve_window:]) >= solve_count


# ── 3. 경험 저장과 재현 (Experience Replay) ────────────────
def store_experience(s, a, r, s_next, terminated):
    """[20_6 변경] 메모리가 가득 차면 가장 오래된 자리에 덮어쓴다. 우선순위를 같은 위치에 둔다."""
    global memory_position
    if len(R) < replay_memory_siz:
        R.append((s, a, r, s_next, terminated))
    else:
        R[memory_position] = (s, a, r, s_next, terminated)
    priorities[memory_position] = max_priority  # [20_6 추가] 새 경험은 가장 높은 우선순위로 시작해 한 번은 뽑히기 쉽게 한다.
    memory_position = (memory_position + 1) % replay_memory_siz


def update_priorities(indices, td_error):
    """[20_6 추가] 방금 학습한 경험의 우선순위를 새 오차로 바꾼다. p = (|δ| + 0.01)^α"""
    global max_priority
    priorities[indices] = (np.abs(td_error) + 0.01) ** per_alpha
    max_priority = max(max_priority, priorities[indices].max())


def sample_mini_batch():
    """[20_6 변경] 우선순위에 비례하는 확률로 64개를 뽑고, 뽑힌 확률에 맞는 보정값을 계산한다."""
    # P(i) = p_i / Σ p_k
    cumulative = np.cumsum(priorities[:len(R)])
    total = cumulative[-1]
    # [20_6 추가] 누적합에서 위치를 찾는다. 우선순위가 클수록 차지하는 구간이 넓어 자주 뽑힌다.
    indices = np.minimum(np.searchsorted(cumulative, np.random.random(batch_siz) * total), len(R) - 1)
    mini_batch = [R[index] for index in indices]
    # [20_6 추가] w_i = (N · P(i))^(−β). 자주 뽑히는 경험일수록 작아진다. 가장 큰 값이 1이 되게 나눈다.
    beta = per_beta_start + (1 - per_beta_start) * i / n_episode  # i는 현재 에피소드 번호
    weights = (len(R) * priorities[indices] / total) ** (-beta)
    weights /= weights.max()
    # 같은 인덱스 i의 s, a, r, s_next, terminated는 모두 한 번의 경험에 속한다.
    s = np.asarray([sample[0] for sample in mini_batch])
    a = [sample[1] for sample in mini_batch]
    r = [sample[2] for sample in mini_batch]
    s_next = np.asarray([sample[3] for sample in mini_batch])
    terminated = [sample[4] for sample in mini_batch]

    return s, a, r, s_next, terminated, indices, weights  # [20_6 변경]


# ── 4. Q-learning의 목표값과 신경망 학습 ──────────────────
@torch.no_grad()
def next_state_value(s_next):
    """[표준 DQN] 타깃 모델이 다음 행동을 고르고 그 가치까지 평가한다."""
    # 예를 들어 타깃 출력이 [10.5, 12.3]이면 오른쪽(1)의 값 12.3을 쓴다.
    # 타깃은 매번 1%씩만 바뀌므로, 같은 경험의 목표값도 갑자기 바뀌지 않고 천천히 움직인다.
    target_q = target_model(torch.as_tensor(s_next, dtype=torch.float32))
    return target_q.amax(dim=1).numpy()  # 각 행에서 max_b Qθ⁻(s′, b)


def calculate_targets(Y, a, r, next_q, terminated):
    """실행한 행동 a의 칸만 TD 목표값으로 교체한다."""
    # Y.shape은 (64, 2), next_q.shape은 (64,). a, r, terminated는 길이 64인 리스트이고, terminated의 값은 True/False이다.
    # a[i]는 환경에서 실제 실행한 행동이다. 다음 상태의 행동과 구분한다.
    for i in range(batch_siz):
        if terminated[i]:
            Y[i, a[i]] = r[i]  # CartPole은 실패로 종료되는 스텝도 보상 1. 종료 후 미래 보상은 더하지 않는다.
        else:
            # y = r + γ max_b Qθ⁻(s′, b)
            Y[i, a[i]] = r[i] + gamma * next_q[i]
    return Y


def update_network(X, Y, a, weights):
    """목표값과 예측값 사이의 평균제곱오차를 줄이도록 Adam으로 한 번 갱신한다."""
    optimizer.zero_grad()  # 이전 학습에서 계산한 기울기를 지운다.

    # 이번에는 역전파에 필요한 계산 과정을 기록하며 다시 예측한다.
    Y_pred = model(torch.as_tensor(X, dtype=torch.float32))
    # TD 오차 δ = y − Qθ(s, a). 선택하지 않은 행동은 목표와 예측이 같아 오차가 0이다.
    # MSE는 출력 전체에 대해 평균을 낸다. L = Σᵢ δᵢ² / (batch_siz × a_dim)
    target = torch.as_tensor(Y, dtype=torch.float32)
    losses = loss_fn(Y_pred, target)  # [20_6 변경] 평균을 내기 전의 제곱오차 (64, 2)
    loss = (torch.as_tensor(weights, dtype=torch.float32).unsqueeze(1) * losses).mean()  # [20_6 변경] 경험마다 보정값을 곱한 뒤 평균
    loss.backward()   # 역전파로 손실의 기울기 ∇θL을 계산한다.
    optimizer.step()  # Adam이 기울기를 이용해 θ를 갱신한다.
    return (target - Y_pred.detach()).numpy()[np.arange(batch_siz), a]  # [20_6 추가] 실행한 행동의 TD 오차 δ


def model_learning():
    """경험을 뽑아 TD 목표값을 만들고 신경망을 한 번 학습한다."""
    s, a, r, s_next, terminated, indices, weights = sample_mini_batch()  # [20_6 변경] 뽑은 위치와 보정값도 받는다.
    X = s

    # s/s_next.shape은 (64, 4): 경험에서 뽑은 상태 64개 × 상태별 연속값 4개. 64는 batch_siz이다.
    # Y.shape은 (64, 2): 상태 64개 × 각 상태에서 두 행동의 Q값
    # Y[i, a]는 i번째 상태에서 행동 a의 Q값이다.
    Y = predict_q(s)               # 현재 상태의 두 Q값을 온라인 모델로 예측한다.
    next_q = next_state_value(s_next)  # [비교] 다음 상태에서 가져올 값이 달라지는 부분(θ⁻)
    # Y.shape은 (64, 2), next_q.shape은 (64,). a, r, terminated는 길이 64인 리스트이고, terminated의 값은 True/False이다.
    Y = calculate_targets(Y, a, r, next_q, terminated)
    td_error = update_network(X, Y, a, weights)  # [20_6 변경]
    update_priorities(indices, td_error)         # [20_6 추가] 방금 계산한 오차로 우선순위를 고친다.


@torch.no_grad()
def sync_target_model():
    """한 번 학습할 때마다 온라인 가중치를 타깃에 조금씩 섞는다(소프트 업데이트)."""
    # 역전파로 학습하는 모델은 온라인 모델뿐이다. 타깃은 온라인 모델을 천천히 따라간다.
    for target_w, w in zip(target_model.parameters(), model.parameters()):
        target_w.copy_((1 - tau) * target_w + tau * w)  # θ⁻ ← (1 − τ)θ⁻ + τθ


def adjust_learning_rate():
    """최근 20회 성적이 좋을수록 학습률을 낮춘다. 에피소드를 시작할 때 한 번 부른다."""
    # 성적 p = 최근 20회 평균 점수 / 500. 20회가 안 됐으면 없는 회차를 0점으로 센다.
    # p = 0이면 학습률 0.001, p = 0.5이면 약 0.0005, p = 1이면 0.000001이다.
    # 잘할 때는 조금씩만 고쳐 좋은 정책을 지키고, 무너지면 학습률이 저절로 커져 다시 빨리 배운다.
    p = sum(epi_scores[-solve_window:]) / (solve_window * solve_score)
    lr = lr_max * (lr_min_ratio + (1 - lr_min_ratio) * (1 - p))
    optimizer.param_groups[0]['lr'] = lr
    return lr


# ── 5. 학습 결과 처리 ─────────────────────────────────────
def save_model(model):
    """현재 파이썬 파일 아래의 model 폴더에 신경망 가중치를 저장한다."""
    model_dir = Path(__file__).resolve().parent / 'model'
    model_dir.mkdir(exist_ok=True)
    torch.save(model.state_dict(), model_dir / '20_6_cartpole_per.pth')  # 파일 이름


def print_convergence(epi_scores):
    """100회씩 나눠 평균과 최저 점수를 출력해 뒤로 갈수록 500에 모이는지 확인한다."""
    for k in range(0, len(epi_scores), 100):
        block = epi_scores[k:k + 100]
        print(k + 1, '~', k + len(block), '회 | 평균:', np.mean(block), '| 최저:', min(block),
              '| 500점 횟수:', sum(score >= solve_score for score in block))


def plot_scores(epi_scores, learning_rates):
    """위에는 14번과 같은 점수 그래프, 아래에는 학습률의 변화를 그린다."""
    plt.subplot(2, 1, 1)
    plt.plot(range(1, len(epi_scores) + 1), epi_scores)
    plt.title('Converged DQN + per scores for CartPole-v1')  # 그래프 제목
    plt.ylabel('Episode reward')  # 목표 도착 여부 대신 에피소드 누적 보상(버틴 스텝 수)을 표시한다.
    plt.grid()
    plt.subplot(2, 1, 2)
    plt.semilogy(range(1, len(learning_rates) + 1), learning_rates, color='tab:orange')  # 세로축은 로그 눈금
    plt.ylabel('Learning rate')
    plt.xlabel('Episode')
    plt.grid()
    plt.show()


# ── 학습 실행 ──────────────────────────────────────────────
random.seed(seed)
np.random.seed(seed)
torch.manual_seed(seed)
torch.set_num_threads(1)

# CartPole은 처음부터 shape (4,)의 연속값 상태를 반환하므로 원-핫 변환 래퍼가 필요 없다.
# FrozenLake 전용 is_slippery 인수를 제거하고 CartPole-v1을 생성한다.
env = gym.make('CartPole-v1')  # 환경 전환
s_dim = env.observation_space.shape[0]
a_dim = env.action_space.n

model = build_network()  # 온라인 모델 θ
# 가중치가 독립적인 복사본을 만든다. eval()은 추론 모드 설정이고, 복사는 deepcopy가 한다.
target_model = deepcopy(model).eval() # 타깃 모델 θ⁻
updates = 0
loss_fn = nn.MSELoss(reduction='none')  # [20_6 변경] 경험마다 보정값을 곱하기 위해 평균을 나중에 낸다.
optimizer = Adam(model.parameters(), lr=lr_max, eps=1e-7)  # Adam의 eps는 수치 안정화용
R = []  # [20_6 변경] 위치(번호)로 바로 찾기 위해 리스트를 쓴다.
priorities = np.zeros(replay_memory_siz)  # [20_6 추가] 경험별 우선순위
max_priority = 1.0                        # [20_6 추가] 지금까지의 최고 우선순위
memory_position = 0                       # [20_6 추가] 다음에 저장할 위치
epi_scores = []
learning_rates = []  # 에피소드마다 사용한 학습률

for i in range(n_episode):
    s, info = env.reset(seed=seed if i == 0 else None)  # 새 에피소드를 시작한다. 신경망과 경험 메모리는 유지한다.
    episode_score = 0
    solved = is_solved()  # 성공 기준을 채웠으면 이번 에피소드는 탐험하지 않는다. 학습은 계속한다.
    learning_rates.append(adjust_learning_rate())  # 최근 성적에 맞춰 학습률을 정한다.

    while True:
        # ① 실제 행동은 온라인 모델과 소프트맥스 탐험으로 정한다.
        y_ = predict_q(s.reshape([1, s_dim]))[0]
        a = softmax_select(y_, solved)

        # ② 경험 저장
        s_next, r, terminated, truncated, info = env.step(a)
        store_experience(s, a, r, s_next, terminated)

        # ③ 경험이 193개 쌓인 시점부터 매 스텝 한 번 학습한다.
        if len(R) > batch_siz * 3:
            model_learning()
            updates += 1
            sync_target_model()

        # ④ 상태를 바꾼다. 줄여 나갈 ε이 없다.
        s = s_next
        episode_score += r

        # ⑤ 시간 제한만 걸리면 반복문은 끝내되 TD 목표에는 다음 상태의 가치를 포함한다.
        if terminated or truncated:
            epi_scores.append(episode_score)
            break

    print(i + 1, '번째 에피소드의 누적 보상:', epi_scores[i])  # CartPole의 에피소드 점수를 출력한다.

save_model(model)
env.close()
print_convergence(epi_scores)
plot_scores(epi_scores, learning_rates)
