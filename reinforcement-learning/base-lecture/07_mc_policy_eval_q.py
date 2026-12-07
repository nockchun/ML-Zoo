# 몬테카를로 방법으로 정책 평가(행동 가치 함수 계산)
# [변경] q_π(s,a) = E_π[G_t | S_t=s, A_t=a]
#        상태 s에서 행동 a를 한 뒤 정책 π를 따를 때의 리턴을 평균낸다.
import gymnasium as gym
import numpy as np

env = gym.make('FrozenLake-v1', is_slippery=False, render_mode='ansi')

nS = env.observation_space.n
nA = env.action_space.n  # [변경] Q를 상태 × 행동 크기로 만들기 위해 행동 수 추가

def generate_episode(env, policy):
    z = []
    s, info = env.reset()

    while True:
        a = np.random.choice([0,1,2,3], p=policy[s])
        s_next, r, terminated, truncated, info = env.step(a)
        z.append([s, a, r])
        s = s_next

        if terminated or truncated:
            z.append([s_next, None, None])
            break

    return z

def policy_evaluation_q(env, policy, gamma=0.99):  # [변경] V 평가 → Q 평가
    Q = np.zeros((nS, nA))  # [변경] Q[s][a]: 상태 s에서 행동 a를 한 경우의 가치
    returns = [[[] for j in range(nA)] for i in range(nS)]  # [변경] (상태, 행동)별 리턴 모음

    for _ in range(10000):
        epi = generate_episode(env, policy)
        R = 0

        for t in range(len(epi)-2, -1, -1):
            s, a, r = epi[t][0], epi[t][1], epi[t][2]  # [변경] 행동 a도 추출
            R = r + gamma*R
            returns[s][a].append(R)  # [변경] 모든 (s,a) 방문의 리턴 G_t를 저장
            Q[s][a] = np.mean(returns[s][a])  # [변경] 해당 리턴들의 평균으로 추정

    return Q  # [변경] 상태별 V 대신 (상태, 행동)별 Q 반환

pi_random = [[0.25,0.25,0.25,0.25] for i in range(nS)]
pi_improve = [[0,0.5,0.5,0] for i in range(nS)]
# [변경] 방문하지 않은 (s,a)의 Q는 초기값 0으로 남으며, 추정된 가치가 아니다.
#        pi_improve는 ←, ↑를 선택하지 않으므로 이 행동들의 Q를 추정하지 못한다.

def print_q_grid(Q):
    Q_grid = Q.reshape(4, 4, nA)  # 행 4개 × 열 4개 × 행동 4개

    for row in Q_grid:
        cells = ['[' + ', '.join(f'{value:.5f}' for value in cell) + ']'
                 for cell in row]
        print('  '.join(cells))

print('[+] 랜덤정책의 행동 가치 함수 (각 칸: [←, ↓, →, ↑]):')
print_q_grid(policy_evaluation_q(env, pi_random))

print('\n[+] 발전된 방향의 행동 가치 함수 (각 칸: [←, ↓, →, ↑]):')
print_q_grid(policy_evaluation_q(env, pi_improve))

env.close()  # [변경] 두 정책을 모두 평가한 뒤 환경 종료