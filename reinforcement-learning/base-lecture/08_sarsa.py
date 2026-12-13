# FrozenLake SARSA 학습
import gymnasium as gym
import numpy as np


def print_q_grid(Q):
    # Q.shape = (16, 4): 상태 16개 × 행동 4개의 Q값.
    nA = Q.shape[1]  # 행동 개수. 외부 변수에 의존하지 않고 Q에서 구한다.
    Q_grid = Q.reshape(4, 4, nA)  # 행 4개 × 열 4개 × 행동 4개.

    # 각 칸의 값 순서: [왼쪽, 아래, 오른쪽, 위]. 소수점 다섯째 자리까지 출력.
    for row in Q_grid:
        cells = ['[' + ', '.join(f'{value:.5f}' for value in cell) + ']' for cell in row]
        print('  '.join(cells))


def greedy_select(x):
    # argmax_a Q(s,a): Q값이 가장 큰 행동 선택. 최댓값을 가진 행동이 2개 이상이면 그중 하나를 무작위로 선택한다.
    return np.random.choice(np.argwhere(x == np.max(x)).flatten())


# [변경 1] 현재 행동과 다음 행동에 같은 ε-탐욕 정책을 쓰도록 함수로 묶는다.
def epsilon_greedy(Q, s, eps, nA):
    # 확률 ε로 모든 행동 중 무작위 선택, 확률 1-ε로 최대 Q값의 행동 선택.
    # π(a|s) = ε/|A| + (1-ε)·I[a∈M(s)]/|M(s)|
    
    # M(s)는 최대 Q값의 행동 집합. 탐색에서도 최대 Q값의 행동이 뽑힐 수 있다.
    if np.random.random() < eps:
        return np.random.randint(0, nA)
    return greedy_select(Q[s, :])


def SARSA(env, gamma=0.99, rho=0.01, eps=1.0, eps_decay=0.999, eps_min=0.05):
    # Q(s,a): 상태 s에서 행동 a를 한 뒤 얻을 할인 누적보상의 추정값.
    # gamma = γ: 할인율, rho = α: 학습률, eps = ε: 탐색 확률.
    # SARSA는 실제 행동을 선택하는 ε-탐욕 정책의 행동가치를 학습한다.
    # ε가 줄어들면서 이 정책도 바뀐다. 원본과 동일하게 ε는 최소 0.05로 유지한다.
    Q = np.zeros((env.observation_space.n, env.action_space.n))
    # Q(s,a) = 0: 모든 상태·행동의 초기 추정값을 0으로 둔다.

    for i in range(10000):
        s, info = env.reset()
        # [변경 2] 첫 행동 A_t ~ π_ε(·|S_t)를 while문에 들어가기 전에 선택한다.
        a = epsilon_greedy(Q, s, eps, env.action_space.n)

        while True:
            # 이미 선택한 행동 a를 실제로 실행한다.
            s1, r, terminated, truncated, info = env.step(a)

            # 원본과 같이 매 행동 후 ε ← max(ε_min, ε × decay).
            # [변경 3] 다음 행동을 고르기 전에 줄여, 다음 행동에 갱신된 ε를 적용한다.
            eps = max(eps_min, eps * eps_decay)

            if terminated:
                # 종료 시에는 두 알고리즘이 같다. 다음 행동을 선택할 필요가 없다.
                # 목표 y = r; Q(s,a) ← Q(s,a) + α[r - Q(s,a)]
                Q[s, a] = Q[s, a] + rho * (r - Q[s, a])
            else:
                # [변경 4] 다음 상태에서 ε-탐욕 정책으로 다음 행동 a1을 먼저 선택.
                # a1 = A_{t+1} ~ π_ε(·|S_{t+1}): 탐색 행동일 수도 있다.
                a1 = epsilon_greedy(Q, s1, eps, env.action_space.n)

                # [변경 5] max_b Q(s1,b) 대신, 선택한 다음 행동의 Q(s1,a1)을 사용.
                # SARSA 목표: y = r + γ Q(s1,a1)
                # TD 오차 δ = y - Q(s,a)
                # Q(s,a) ← Q(s,a) + αδ  (기존값 + 학습률 × 오차)
                Q[s, a] = Q[s, a] + rho * (
                    r + gamma * Q[s1, a1] - Q[s, a]
                )

            # 시간제한이면 반복은 멈추되, 위에서는 다음 Q값을 반영한다.
            # 이 경우 a1은 계속 진행했다면 할 행동으로, 실제로 실행하지는 않는다.
            if terminated or truncated:
                break

            # [변경 6] 갱신에 사용한 다음 행동을 다음 반복에서 그대로 실행한다.
            # (S_t, A_t) ← (S_{t+1}, A_{t+1}). 여기서 행동을 다시 뽑지 않는다.
            s, a = s1, a1

    # 학습 후 표시할 탐욕 정책: π(s) = argmax_a Q(s,a).
    # 학습 중 ε-탐욕 정책과 구분한다. 이 반환값이 항상 최적임을 보장하지는 않는다.
    pi = env.observation_space.n * [None]
    for s in range(env.observation_space.n):
        pi[s] = np.argmax(Q[s])
    return pi, Q


# 원본과 동일한 환경: 미끄러짐 없음. 목표 보상 1, 그 외 0.
env = gym.make('FrozenLake-v1', is_slippery=False, render_mode='ansi')
pi, Q = SARSA(env)
# 구멍·목표 상태는 Q값을 갱신하지 않으므로 그 칸의 행동 번호 0에는 의미가 없다.
print('학습한 탐욕 정책 (0=왼쪽, 1=아래, 2=오른쪽, 3=위):\n', np.array(pi).reshape(4, 4))
# 각 칸은 FrozenLake의 상태 위치에 대응하며, 구멍·목표 칸의 Q값은 0이다.
print('\nQ 함수 (각 칸: [왼쪽, 아래, 오른쪽, 위]):')
print_q_grid(Q)
env.close()
