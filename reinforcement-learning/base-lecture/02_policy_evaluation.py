# 벨만 방정식을 이용한 랜덤 정책 평가
# 정책 평가(DP)는 학습(Learning)이 아닌 계산(Planning)
import gymnasium as gym
import numpy as np
from pprint import pprint

# MDP 정의: FrozenLake 4×4
#   S = {0, ..., 15}, A = {0:←, 1:↓, 2:→, 3:↑}
#   P, R = env.unwrapped.P 안에 들어 있음 (목표 도착 시 r = 1, 나머지 0)
#   is_slippery=False → 결정적 환경 (행동하면 결과가 하나로 정해짐)
env = gym.make('FrozenLake-v1', is_slippery=False, render_mode='ansi')

nS = env.observation_space.n    # S (상태 공간의 크기)
nA = env.action_space.n         # A (행동 공간의 크기)
P  = env.unwrapped.P            # P, R  (P[s][a] = [(prob, s', r, done), ...])
gamma = 0.9  # 할인율 γ: 바로 받는 보상은 그대로, k단계 더 늦은 보상은 γ^k배 반영
# 균등 랜덤 정책 π를 만든다. 모양은 (상태 수 16, 행동 수 4)이다.
# 모든 상태에서 [왼쪽, 아래, 오른쪽, 위]를 각각 1/4의 확률로 선택한다.
# 각 행의 확률 합은 1이며, 이 정책은 평가하는 동안 바뀌지 않는다.
pi = np.ones((nS, nA)) / nA
print("[+] 정책 π의 모양:", pi.shape, pi[0], "0:←, 1:↓, 2:→, 3:↑")
print("[+] [(prob, s', r, done)]")
pprint(P)

# ═══════════════════════════════════════════════════════════════════
# 정책 평가
#   주어진 것 : MDP (S, A, P, R, γ) + 평가할 정책 π
#   계산할 것 : 가치 함수 v_π(s) = "상태 s에서 π를 따를 때의 기대 (할인) 리턴"
#   사용하는 식 (벨만 기대 방정식, 결정적 환경):
#       v_π(s) = Σ_a π(a|s) · ( r + γ · v_π(s') )
#   v_π(s)를 구하려면 v_π(s')가 필요한 연립방정식이므로,
#   V를 0에서 시작해 이 식으로 계속 덮어쓰면서 값이 변하지 않을 때까지 반복한다.
# ═══════════════════════════════════════════════════════════════════
def policy_evaluation(env, policy):
    # MDP의 S: 상태 수 |S|만큼 배열을 만들고 모든 V(s)를 0으로 초기화
    V = np.zeros(nS) # 가치 함수를 저장할 표

    while True: # 수렴할 때까지 반복
        V_prev = V.copy() # 수렴 확인용 반복 직전 가치 함수

        for state in range(nS): # 모든 상태 s ∈ S에 대해. 
            v = 0
            # Σ_a π(a|s) : MDP의 A(모든 행동)에 대해, 정책 π가 그 행동을 고를 확률로 가중
            for action, action_prob in enumerate(policy[state]): # 벨만 방정식
                # MDP의 P와 R: 환경 모델에서 (s, a)의 결과를 꺼낸다
                # P[s][a] = [(전이확률, 다음 상태 s', 보상 r, 종료 여부), ...]
                # [0]: 첫 번째 결과만 사용 → 결과가 하나뿐인 "결정적 환경"을 가정
                prob, next_state, reward, terminated = P[state][action][0]

                # π(a|s) · ( r + γ · V(s') ) : 한 걸음 보상 + 할인된 "도착한 곳의 가치"
                #    종료 상태의 V는 항상 0으로 남으므로 따로 처리하지 않아도 된다
                q = reward + (gamma * V[next_state])
                v += action_prob * q
            V[state] = v # 벨만 방정식의 우변으로 V(s)를 갱신
        
        print('[+] π의 가치 함수 계산중...:\n', np.round(V.reshape([4,4]),4))

        # 가장 크게 바뀐 값이 1e-4보다 작으면 수렴으로 보고 멈춘다
        if np.max(np.abs(V - V_prev)) < 1e-4:
            break
    return V # V ≈ v_π

V=policy_evaluation(env, pi)
print('\n[+] 랜덤 정책 π의 가치 함수:\n', np.round(V.reshape([4,4]),4))
