# Dynamic Programming - 가치 반복
import gymnasium as gym
import numpy as np

# MDP 정의: FrozenLake 4×4
#   S = {0, ..., 15}, A = {0:←, 1:↓, 2:→, 3:↑}
#   P, R = env.unwrapped.P 안에 들어 있음 (목표 도착 시 r = 1, 나머지 0)
#   [변경] is_slippery=True → 확률적 환경 (같은 행동에도 결과가 달라질 수 있음)
env = gym.make('FrozenLake-v1', is_slippery=True, render_mode='ansi')

nS = env.observation_space.n    # S (상태 공간의 크기)
nA = env.action_space.n         # A (행동 공간의 크기)
P  = env.unwrapped.P            # P, R  (P[s][a] = [(prob, s', r, done), ...])
gamma = 0.9  # 할인율 γ: 바로 받는 보상은 그대로, k단계 더 늦은 보상은 γ^k배 반영

# ═══════════════════════════════════════════════════════════════════
# [변경] 가치 반복 (확률적 MDP)
#   주어진 것 : MDP (S, A, P, R, γ)  ← env.unwrapped.P 안에 P와 R이 들어 있음
#   찾을 것  : 최적 가치 함수 v*와 최적 정책 π*
#   [변경] 사용하는 식 (벨만 최적 갱신식):
#       V(s) ← max_a Σ_(s',r) p(s',r|s,a) [r + γ·V(s')]
#       결과 하나의 값 대신, 가능한 결과들의 확률 가중합을 사용한다.
#   정책 반복과 달리 정책 없이 가치 함수만 반복해서 개선한다.  v₀ → v₁ → … → v*
#   (벨만 기대 방정식의 Σ_a π(a|s) 평균을 max_a 최댓값으로 바꾼 것)
# ═══════════════════════════════════════════════════════════════════
def value_iteration(env):
    # MDP의 S: 상태 수 |S|만큼 배열을 만들고 모든 V(s)를 0으로 초기화
    V = np.zeros(nS) # 가치 함수를 저장할 표

    # 최적 가치 함수 v* 계산
    while True: # 최적 가치 함수 추정. 수렴할 때까지 반복
        V_prev = V.copy() # 수렴 확인용 반복 직전 가치 함수

        for state in range(nS): # 모든 상태 s ∈ S에 대해
            q = np.zeros(nA) # MDP의 A: 행동별 값을 담을 배열

            for action in range(nA): # 모든 행동 a ∈ A를 비교
                # [변경] 결과 하나인 [0]만 가져오지 않고, 가능한 전이 결과를 모두 순회
                for prob, next_state, reward, terminated in P[state][action]:
                    # [변경] 각 결과의 확률 prob를 곱해 누적: Σ p·[r + γ·V(s')]
                    q[action] += prob * (reward + gamma*V[next_state])
            V[state] = np.max(q) # 벨만 최적 갱신: V(s) ← max_a q(s,a)

        if np.max(np.abs(V - V_prev)) < 1e-8: # 변화가 충분히 작으면 수렴
            break

    # 최적 가치 함수로부터 최적 정책 구하기
    # [변경] 각 행동의 확률 가중합 q(s,a)가 가장 큰 행동을 선택한다.
    pi = [0 for i in range(nS)] # 최적 가치 함수로부터 최적 정책 구하기

    for state in range(nS): # 모든 상태 s ∈ S에 대해
        q = np.zeros(nA)

        for action in range(nA): # 모든 행동 a ∈ A를 비교
            # [변경] 정책 추출에서도 가능한 전이 결과 전체를 순회한다.
            for prob, next_state, reward, terminated in P[state][action]:
                # [변경] 각 결과의 확률로 가중합하여 행동가치를 계산한다.
                q[action] += prob * (reward + gamma*V[next_state])
        pi[state] = np.argmax(q) # π*(s) ∈ argmax_a q*(s,a)

    return pi, V # π*와 v*의 근삿값 반환

pi,V=value_iteration(env)
print('[+] 최적 정책 (0:←, 1:↓, 2:→, 3:↑):\n',np.array(pi).reshape([4,4])) # 각 칸의 최적 행동 번호
print('[+] 최적 가치 함수:\n',np.round(V.reshape([4,4]),4)) # 각 칸의 v*(s) 근삿값