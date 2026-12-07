# 몬테카를로 방법으로 정책 평가(상태 가치 함수 계산)
# ═══════════════════════════════════════════════════════════════════
# 몬테카를로 정책 평가 (알고리즘 4-1)
#   주어진 것 : 평가할 정책 π, 환경과 상호작용할 수 있는 env (env.step)
#   모르는 것 : MDP의 P와 R  ← env.unwrapped.P를 전혀 사용하지 않는다 (모델 자유)
#   계산할 것 : 상태 가치 함수 v_π(s)
#
#   ※ 벨만 방정식을 쓰지 않는다. 가치 함수의 "정의"를 그대로 계산한다:
#       v_π(s) = E[ G | s ]  ≈  (s에서 시작된 리턴들의 평균)
#     대신 리턴은 G_t = r_t + γ·G_{t+1} 로 뒤에서부터 계산한다
#     (벨만 방정식과 모양은 같지만, 기댓값이 아니라 실제 한 에피소드의 값)
# ═══════════════════════════════════════════════════════════════════
import gymnasium as gym
import numpy as np

# MDP 정의: FrozenLake 4×4
#   S = {0, ..., 15}, A = {0:←, 1:↓, 2:→, 3:↑}
#   P, R = env.unwrapped.P 안에 들어 있음 (목표 도착 시 r = 1, 나머지 0)
#   [변경] is_slippery=True → 확률적 환경 (같은 행동에도 결과가 달라질 수 있음)
env = gym.make('FrozenLake-v1', is_slippery=False, render_mode='ansi')

nS = env.observation_space.n    # S (상태 공간의 크기)

def generate_episode(env, policy):
    """정책 π를 따라 에피소드 하나를 생성: [-,s0] a0 [r0,s1] a1 … [r_{T-1},s_T]"""
    z = [] # 에피소드 기록: [[s, a, r], ...]
    s, info = env.reset() # 시작 상태 s₀ (FrozenLake는 항상 0)

    while True:
        a = np.random.choice([0,1,2,3], p=policy[s]) # 에이전트: a ~ π(·|s)
        s_next, r, terminated, truncated, info = env.step(a) # 환경: MDP의 P, R에 따라 s', r 결정
        z.append([s, a, r]) # [상태, 행동, 보상] 기록
        s = s_next # 다음 상태로 이동

        if terminated or truncated: # 구멍/목표 도착 또는 100스텝 초과
            z.append([s_next, None, None]) # 마지막 상태 기록 (행동, 보상 없음)
            break
    
    return z

def policy_evaluation_v(env, policy, gamma=0.99):
    V = np.zeros(nS) # 모든 v(s) = 0 으로 초기화 (MDP의 S)
    returns=[[] for i in range(nS)]   # 모든 Z(s) = 공집합 (상태별 리턴 모음)
    for _ in range(10000): # 수렴 조건 대신 에피소드 10000개로 고정
        epi = generate_episode(env, policy) # π로 에피소드 생성
        R = 0 # 리턴(받은 보상) 초기화
        # 마지막 스텝부터 거꾸로: t = T-1, …, 1, 0  (마지막 원소 [s_T, None, None]은 제외. 그래서 -2(index가 0부터 시작하므로))
        for t in range(len(epi)-2, -1, -1): # range(start, stop, step) → start부터 stop-1까지 step만큼 감소
            s, r = epi[t][0], epi[t][2] # 상태와 보상 추출
            R = r + gamma*R # G_t = r_t + γ·G_{t+1}  (MDP의 γ 사용)
            returns[s].append(R) # 리턴 G_t를 Z(s_t)에 삽입 (모든 방문)
            V[s] = np.mean(returns[s]) # v(s_t) = average(Z(s_t))  ← 식 (4.2)
    
    return V

# ── 평가할 정책 π (pi[s][a] = π(a|s)) ──
pi_random=[[0.25,0.25,0.25,0.25] for i in range(nS)] # 랜덤 정책: 네 방향 1/4씩
pi_improve=[[0,0.5,0.5,0] for i in range(nS)] # ↓, →만 1/2씩 (목표 쪽으로만 이동)

np.set_printoptions(precision=5)
print('[+] 랜덤정책의 상태 가치 함수:\n',policy_evaluation_v(env,pi_random).reshape([4,4]))
print('[+] 발전된 방향의 상태 가치 함수:\n',policy_evaluation_v(env,pi_improve).reshape([4,4]))

env.close()
