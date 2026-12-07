# Dynamic Programming - 정책 반복
import gymnasium as gym
import numpy as np

# MDP 정의: FrozenLake 4×4
#   S = {0, ..., 15}, A = {0:←, 1:↓, 2:→, 3:↑}
#   P, R = env.unwrapped.P 안에 들어 있음 (목표 도착 시 r = 1, 나머지 0)
#   is_slippery=False → 결정적 환경 (행동하면 결과가 하나로 정해짐)
env = gym.make('FrozenLake-v1', is_slippery=False, render_mode='ansi')

nS = env.observation_space.n    # S (상태 공간의 크기)
nA = env.action_space.n         # A (행동 공간의 크기)
P  = env.unwrapped.P            # P, R  (P[s][a] = [(prob, s', r, done), ...])
gamma = 0.9  # 할인율 γ: 바로 받는 보상은 그대로, k단계 더 늦은 보상은 γ^k배 반영

# ═══════════════════════════════════════════════════════════════════
# 정책 반복 (결정론 MDP) = 정책 평가(E)와 정책 개선(I)을 번갈아 반복
#   주어진 것 : MDP (S, A, P, R, γ)  ← env.unwrapped.P 안에 P와 R이 들어 있음
#   찾을 것   : 최적 정책 π*와 최적 가치 함수 v*
#   E: 벨만 기대 방정식  v_π(s) = r + γ·v_π(s') (정책이 고른 행동 하나로 계산)
#   I: 탐욕적 개선      π(s)  = argmax_a ( r + γ·v_π(s') ) (모든 행동을 비교해 최선 선택)
# ═══════════════════════════════════════════════════════════════════
def policy_iteration(env):
    # MDP의 S: 상태 수 |S|만큼 배열을 만들고 모든 V(s)를 0으로 초기화
    V = np.zeros(nS) # 가치 함수를 저장할 표
    # 정책 π 초기화: 모든 상태에서 행동 0(←)을 고르는 "결정적 정책"
    # pi[s] = 상태 s에서 고를 행동 하나 (확률표가 아니라 행동 번호를 저장)
    pi = [0 for i in range(nS)] # 정책을 행동 0으로 초기화

    while True:
        # E: 정책 평가
        #   현재 정책 pi의 가치 v_π를 계산한다.
        #   정책이 결정적이라 π(a|s)는 고른 행동 하나만 1이므로, 벨만 기대 방정식의
        #   Σ_a π(a|s)(…)가 사라지고  V(s) = r + γ·V(s')  만 남는다.
        while True: # E (정책 평가)
            V_prev = V.copy() # 수렴 확인용 반복 직전 가치 함수

            for state in range(nS): # 모든 상태 s ∈ S
                action = pi[state] # 정책이 고른 행동 a = π(s)
                # MDP의 P와 R: (s, a)의 결과 (전이확률, s', r, 종료 여부)
                #   [0] → 결과가 하나뿐인 결정적 환경을 가정 (prob = 1이라 곱하지 않음)
                prob, next_state, reward, terminated = P[state][action][0]
                v = reward + gamma*V[next_state] # 벨만 방정식: r + γ·V(s')
                V[state] = v
            if np.max(np.abs(V - V_prev)) < 1e-8: # 변화가 충분히 작으면 평가 종료
                break

        # I: 정책 개선
        #   방금 구한 V로 각 상태에서 모든 행동의 가치 q(s,a)를 계산하고,
        #   그중 가장 큰 행동으로 정책을 바꾼다 (탐욕적 정책).
        converged=True # 일단 "안 바뀜"으로 가정
        for state in range(nS): # 모든 상태 s ∈ S
            action_prev = pi[state] # 바꾸기 전 행동 저장
            q = np.zeros(nA) # MDP의 A: 행동 수만큼 q 배열
            for action in range(nA):           # 모든 행동 a ∈ A를 비교
                prob, next_state, reward, terminated = P[state][action][0]   # P, R
                q[action] = reward + gamma*V[next_state] # q(s,a) = r + γ·V(s')  (행동 가치)
            pi[state] = np.argmax(q) # π(s) = argmax_a q(s,a)
            if pi[state] != action_prev: # 하나라도 바뀌면 아직 수렴 전
                converged = False
        
        if converged: # 정책이 전혀 안 바뀌면 (여전히 True 이면)
            break # π = π*, V = v* 이므로 종료
    
    return V, pi # v*와 π* 반환

V, pi = policy_iteration(env)

print('[+] 최적 정책 (0:←, 1:↓, 2:→, 3:↑):\n',np.array(pi).reshape([4,4])) # 각 칸의 최적 행동 번호
print('[+] 최적 가치 함수:\n',np.round(V.reshape([4,4]),4)) # 각 칸의 v*(s)



