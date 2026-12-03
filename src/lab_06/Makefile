# =============================================================================
# 실습 6 빌드 파일 (라즈베리파이에서 직접 빌드할 때 사용)
#
# 처음 한 번:  sudo apt install -y v4l-utils ffmpeg
#             (v4l2-ctl로 카메라 확인, ffprobe/ffplay로 결과 확인)
#
#   make           두 프로그램(photo, videorec)을 모두 빌드
#   make photo     6-A 사진 촬영만 빌드
#   make videorec  6-B 영상 녹화만 빌드
#   make clean     빌드 결과 지우기
#
# V4L2는 커널 기능이고 ioctl()은 C 라이브러리에 들어 있어서 링크할 라이브러리가 없다.
# =============================================================================

CXX      ?= g++
CXXFLAGS := -std=c++14 -Wall -Wextra

COMMON := v4l2_capture.hpp ../common/signal_stop.hpp
PROGRAMS := photo videorec

all: $(PROGRAMS)

photo: 00_photo_capture.cc $(COMMON)
	$(CXX) $(CXXFLAGS) $< -o $@

videorec: 01_video_record.cc avi_writer.hpp $(COMMON)
	$(CXX) $(CXXFLAGS) $< -o $@

clean:
	rm -f $(PROGRAMS)

.PHONY: all clean
