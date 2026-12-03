"""시험이 agents/ 의 모듈과 다른 시험 파일을 이름으로 바로 부를 수 있게 경로를 더한다.
저장소 맨 위에서: python -m unittest discover -s tests -t ."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "agents"))
