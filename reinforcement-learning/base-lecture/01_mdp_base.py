# MDP 구성요소 확인 및 랜덤 정책으로 FrozenLake 환경에서 에이전트가 움직이는 예제 코드
import gymnasium as gym
import numpy as np
import pprint

# FrozenLake-v1: 얼음 호수에서 구멍을 피해 목표에 도착하는 환경 생성
# render_mode='human': 환경을 사람이 볼 수 있는 창으로 표시
# is_slippery=False: 미끄러짐 없이 선택한 방향으로 이동 (벽에서는 제자리 유지)
env = gym.make('FrozenLake-v1', render_mode='human', is_slippery=False)

# --- MDP 구성요소 ---
nS = env.observation_space.n    # S (상태 공간의 크기)
nA = env.action_space.n         # A (행동 공간의 크기)
P  = env.unwrapped.P            # P, R  (P[s][a] = [(prob, s', r, done), ...])
# pi = np.ones((nS, nA)) / nA   # 균등 랜덤 정책
pi = [0.25, 0.25, 0.25, 0.25]   # 균등 랜덤 정책

print("[+] MDP 구성요소: S, A, P, R, gamma ------------------------------------------------")
print(" - S(상태 집합) : ", nS)
print(" - A(행동 집합) : ", nA)
print(" - P(전이확률) : P[s][a] = [(확률, 다음상태 s', 보상 r, 종료여부), ...]")
pprint.pprint(P)
print(" - R(보상) : 목표에 도착하면 1, 나머지는 모두 0")
print(" - gamma: 에이전트나 알고리즘 쪽에서 정하는 값 (0~1 사이의 값, 1에 가까울수록 먼 미래의 보상까지 고려)\n")

print("[+] 강화학습을 위해 필요한 개념 : π, V, Q ----------------------------------------------")
print(" - π(정책) : ", pi)

# MDP 사이클
state, info = env.reset()  # 새 에피소드 시작: 초기 상태와 부가 정보 반환
env.render()               # 현재 환경 표시 (human 모드에서는 reset/step 시에도 자동 표시)

while True:  # 한 에피소드가 끝날 때까지 행동 선택 → 실행 반복
    action = np.random.choice([0, 1, 2, 3], p=pi)  # 랜덤 정책

    # 행동 실행: 다음 상태, 즉시 보상, 종료 여부, 부가 정보 반환
    obs, reward, terminated, truncated, info = env.step(action)

    state = obs  # 다음 반복에서 사용할 현재 상태 갱신
    # env.render()

    # terminated: 목표 도착·구멍 추락 / truncated: 최대 스텝 수 등 외부 제한
    if terminated or truncated:
        break  # 에피소드 종료 (다시 시작하려면 env.reset() 호출)

env.close()  # 렌더링 창과 환경 자원 정리