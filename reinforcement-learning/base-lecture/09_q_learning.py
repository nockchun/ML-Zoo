# FrozenLake Q-러닝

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
    # argmax_a Q(s,a): Q값이 가장 큰 행동. 최대값이 같으면 무작위로 하나 선택한다.
    return np.random.choice(np.argwhere(x == np.max(x)).flatten())


def Q_learning(env, gamma=0.99, rho=0.01, eps=1.0,
               eps_decay=0.999, eps_min=0.05):
    # 학습 대상 Q(s,a): 상태 s에서 행동 a를 한 뒤 얻을 할인 누적보상의 추정값.
    # gamma = γ: 미래 보상을 얼마나 반영할지 정하는 할인율.
    # rho = α: 새 정보로 기존 Q값을 얼마나 수정할지 정하는 학습률.
    # eps = ε: 무작위로 행동을 선택하는 탐색 확률.
    # Q-러닝은 최적 행동가치 Q*(s,a)를 추정하도록 학습한다.
    Q = np.zeros((env.observation_space.n, env.action_space.n))
    # Q(s,a) = 0: 처음에는 모든 상태·행동의 가치를 0으로 둔다. (16상태 × 4행동)

    for i in range(10000):
        s, info = env.reset()  # s = S_t: 현재 상태. 매 에피소드 시작점으로 초기화.
        while True:
            # ε-탐욕: 확률 ε로 탐색, 확률 1-ε로 현재 Q값이 가장 큰 행동을 선택.
            # π(a|s) = ε/|A| + (1-ε)·I[a∈M(s)]/|M(s)|
            # M(s)는 최대 Q값을 가진 행동들의 집합, I는 조건이 참이면 1, 아니면 0.
            # 탐색에서도 최대 Q값의 행동이 뽑힐 수 있다. |A| = 4.
            if np.random.random() < eps:
                a = np.random.randint(0, env.action_space.n)
            else:
                a = greedy_select(Q[s, :])

            # a = A_t, s1 = S_{t+1}, r = R_{t+1}.
            # 기본 보상: 목표 도착 1, 그 외 0. 구멍이나 목표에 도착하면 terminated=True.
            s1, r, terminated, truncated, info = env.step(a)

            if terminated:
                # 종료 시 미래 보상은 없다: 목표 y = r.
                # Q(s,a) ← Q(s,a) + α[r - Q(s,a)]
                Q[s, a] = Q[s, a] + rho * (r - Q[s, a])
            else:
                # Q-러닝 목표: y = r + γ max_b Q(s1,b)
                # b는 다음 상태에서 가능한 행동을 훑어보기 위한 임시 변수.
                # 실제 다음 행동과 관계없이, 현재 추정값 중 가장 큰 Q값을 사용한다.
                # TD 오차 δ = y - Q(s,a)
                # Q(s,a) ← Q(s,a) + αδ  (기존값 + 학습률 × 오차)
                Q[s, a] = Q[s, a] + rho * (
                    r + gamma * np.max(Q[s1, :]) - Q[s, a]
                )

            s = s1
            # ε ← max(ε_min, ε × decay): 원본처럼 '매 행동 후' 탐색 확률을 줄인다.
            eps = max(eps_min, eps * eps_decay)
            # 시간제한(truncated)도 반복은 멈추지만, 종료상태가 아니므로 위에서 미래 Q를 반영.
            if terminated or truncated:
                break

    # 학습 후 사용할 탐욕 정책: π(s) = argmax_a Q(s,a).
    # 학습 중에는 ε-탐욕, 반환하는 정책은 탐색 없이 최대 Q값의 행동을 선택한다.
    # 원본처럼 np.argmax를 사용하므로 동률이면 번호가 가장 작은 행동을 선택한다.
    pi = env.observation_space.n * [None]
    for s in range(env.observation_space.n):
        pi[s] = np.argmax(Q[s])
    return pi, Q


# is_slippery=False: 미끄러짐 없이 선택한 방향으로 이동한다. 벽에서는 제자리에 머문다.
# render_mode='ansi': 화면 렌더링 대신 문자열로 지도를 얻을 수 있는 모드.
env = gym.make('FrozenLake-v1', is_slippery=False, render_mode='ansi')
pi, Q = Q_learning(env)
# 행동 번호: 0=왼쪽, 1=아래, 2=오른쪽, 3=위. 정책을 지도와 같은 4×4로 표시.
# 구멍·목표 상태의 Q값은 갱신하지 않으므로 그 칸의 행동 번호 0에는 의미가 없다.
print('학습한 탐욕 정책 (0=왼쪽, 1=아래, 2=오른쪽, 3=위):\n', np.array(pi).reshape(4, 4))
# 각 칸은 FrozenLake의 상태 위치에 대응하며, 구멍·목표 칸의 Q값은 0이다.
print('\nQ 함수 (각 칸: [왼쪽, 아래, 오른쪽, 위]):')
print_q_grid(Q)
env.close()
