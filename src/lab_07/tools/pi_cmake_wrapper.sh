#!/usr/bin/env bash
# 실습 7 과제 5용 cmake 래퍼 (Pi에서 bench/compare.py를 돌릴 때만 PATH 앞에 둔다).
#
# compare.py는 "cmake -B <dir> -D..."로 두 모드를 직접 빌드하는데, 이 Pi에는
#   - ONNX Runtime 1.18.1 공식 배포 파일을 받을 수 없어서(GitHub 404) 미리 둔 폴더를 써야 하고,
#   - native 실제 모델은 TVM 런타임(정적 라이브러리)과 헤더 위치를 알려 줘야 한다.
# compare.py를 고치지 않고 그 경로만 덧붙여 진짜 cmake(venv의 CMake 4.x)에 넘긴다.
real_cmake="${REAL_CMAKE:?REAL_CMAKE not set}"
case " $* " in
*" -B "*)
	exec "$real_cmake" "$@" \
		-DONNXRUNTIME_ROOT="$HOME/lab7_deps/ort" \
		-DCCTV_TVM_STATIC_ROOT="$HOME/lab7_deps/tvm-static" \
		-DCCTV_TVM_INCLUDE_ROOT="$HOME/lab7_deps/tvm"
	;;
*)
	exec "$real_cmake" "$@"
	;;
esac
