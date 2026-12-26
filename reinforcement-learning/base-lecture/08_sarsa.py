# FrozenLake SARSA 학습
import gymnasium as gym
import numpy as np

# FrozenLake-v1: 얼음 호수에서 구멍을 피해 목표에 도착하는 환경 생성
# render_mode='human': 환경을 사람이 볼 수 있는 창으로 표시
# is_slippery=False: 미끄러짐 없이 선택한 방향으로 이동 (벽에서는 제자리 유지)
env = gym.make('FrozenLake-v1', render_mode='ansi', is_slippery=False)

# --- MDP 구성요소 ---
nS = env.observation_space.n    # S (상태 공간의 크기)
nA = env.action_space.n         # A (행동 공간의 크기)


# 행동가치함수(Q(s,a))를 frozenlake 4x4 그리드 형태로 출력한다.
def print_q_grid(Q) -> None:
    # Q.shape = (16, 4): 상태 16개 × 행동 4개의 Q값.
    Q_grid = Q.reshape(4, 4, nA)  # 행 4개 × 열 4개 × 행동 4개.

    # 각 칸의 값 순서: [왼쪽, 아래, 오른쪽, 위]. 소수점 넷째 자리까지 출력.
    for row in Q_grid:
        cells = ['[' + ', '.join(f'{value:.4f}' for value in cell) + ']' for cell in row]
        print('  '.join(cells))


# Greedy는 현재 가장 가치가 높다고 추정하는 행동을 선택하고, ε-Greedy는 일정 확률로 다른 행동도 탐색할 기회를 가지는 정책입니다.
def greedy_select(x) -> np.integer:
    # argmax_a Q(s,a): Q값이 가장 큰 행동 선택. 최댓값을 가진 행동이 2개 이상이면 그중 하나를 무작위로 선택한다.
    return np.random.choice(np.argwhere(x == np.max(x)).flatten())


# 현재 행동과 다음 행동에 같은 ε-탐욕 정책을 쓰도록 함수로 묶는다.
def epsilon_greedy(Q, s, eps) -> int | np.integer:
    # 확률 ε로 모든 행동 중 무작위 선택, 확률 1-ε로 최대 Q값의 행동 선택.
    # π(a|s) = ε/|A| + (1-ε)·I[a∈M(s)]/|M(s)|
    
    # M(s)는 최대 Q값의 행동 집합. 탐색에서도 최대 Q값의 행동이 뽑힐 수 있다.
    if np.random.random() < eps: # random(size=None)은 [0,1) 범위의 균등분포 난수. 0~1 사이의 난수를 생성.
        return np.random.randint(0, nA)

    return greedy_select(Q[s, :])


def SARSA(env, gamma=0.99, alp=0.01, eps=1.0, eps_decay=0.999, eps_min=0.05) -> tuple[list[np.integer], np.ndarray]:
    # 학습 대상 Q(s,a): 상태 s에서 행동 a를 한 뒤 얻을 할인 누적보상의 추정값.
    # gamma = γ: 할인율, alp = α: 학습률, eps = ε: 탐색 확률.
    # SARSA는 실제 행동을 선택하는 ε-탐욕 정책의 행동가치를 학습한다.
    # ε가 줄어들면서 이 정책도 바뀐다. ε는 최소 0.05로 유지한다.
    Q = np.zeros((nS, nA)) # Q(s,a) = 0: 처음에는 모든 상태·행동의 가치를 0으로 둔다. (16상태 × 4행동)

    for i in range(10000):
        s, info = env.reset()
        # 첫 행동 A_t ~ π_ε(·|S_t)를 while문에 들어가기 전에 선택한다.
        a = epsilon_greedy(Q, s, eps)

        while True:
            # 이미 선택한 행동 a를 실제로 실행한다.
            s_next, r, terminated, truncated, info = env.step(a)

            # 매 행동 후 ε ← max(ε_min, ε × decay).
            # 다음 행동을 고르기 전에 줄여, 다음 행동에 갱신된 ε를 적용한다.
            eps = max(eps_min, eps * eps_decay)

            if terminated:
                # 종료 시에는 두 알고리즘이 같다. 다음 행동을 선택할 필요가 없다. 종료 상태에서는 미래 보상이 없다.
                # 목표 y = r
                # Q(s,a) ← Q(s,a) + α[r - Q(s,a)]
                Q[s, a] = Q[s, a] + alp * (r - Q[s, a])
            else:
                # 다음 상태에서 ε-탐욕 정책으로 다음 행동 a_next을 먼저 선택.
                # a_next = A_{t+1} ~ π_ε(·|S_{t+1}): 탐색 행동일 수도 있다.
                a_next = epsilon_greedy(Q, s_next, eps)

                # max_b Q(s_next,b) 대신, 선택한 다음 행동의 Q(s_next,a_next)을 사용.
                # SARSA 목표: y = r + γ Q(s_next,a_next)
                # TD 오차 δ = y - Q(s,a)
                # Q(s,a) ← Q(s,a) + αδ  (기존값 + 학습률 × 오차)
                Q[s, a] = Q[s, a] + alp * (r + gamma * Q[s_next, a_next] - Q[s, a])

            if terminated or truncated:
                break

            # 갱신에 사용한 다음 행동을 다음 반복에서 그대로 실행한다.
            # (S_t, A_t) ← (S_{t+1}, A_{t+1}). 여기서 행동을 다시 뽑지 않는다.
            s, a = s_next, a_next

    # 학습 후 표시할 탐욕 정책: π(s) = argmax_a Q(s,a).
    # 학습 중 ε-탐욕 정책과 구분한다. 이 반환값이 항상 최적임을 보장하지는 않는다.
    # np.argmax를 사용하므로 동률이면 번호가 가장 작은 행동을 선택한다.
    pi = nS * [None]
    for s in range(nS):
        pi[s] = np.argmax(Q[s])
    
    return pi, Q

# SARSA 학습 실행
pi, Q = SARSA(env)

# 구멍·목표 상태는 Q값을 갱신하지 않으므로 그 칸의 행동 번호 0에는 의미가 없다.
print('학습한 탐욕 정책 (0=왼쪽, 1=아래, 2=오른쪽, 3=위):\n', np.array(pi).reshape(4, 4))

# 각 칸은 FrozenLake의 상태 위치에 대응하며, 구멍·목표 칸의 Q값은 0이다.
print('\nQ 함수 (각 칸: [왼쪽, 아래, 오른쪽, 위]):')
print_q_grid(Q)

env.close()
