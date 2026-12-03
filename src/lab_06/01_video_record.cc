// =============================================================================
// 실습 6-B: Ctrl+C를 누를 때까지 웹캠 영상을 AVI 파일로 녹화하기
//
// [동작 순서]
//   1) 준비: 6-A와 같다. (장치 열기 -> 형식 설정 -> 버퍼 매핑 -> STREAMON)
//   2) 머리말: AVI 헤더를 먼저 쓰고, 프레임 수와 크기 칸은 0으로 비워 둔다.
//   3) 녹화: 프레임을 꺼내서(Grab) 파일에 쓰고(WriteFrame) 버퍼를 돌려준다(Requeue).
//   4) 마감: Ctrl+C를 누르면 인덱스를 붙이고, 비워 둔 칸을 실제 값으로 채운다(Finalise).
//            프레임률도 30으로 가정하지 않고 "받은 프레임 수 / 실제 녹화 시간"으로 재서 기록한다.
//
// [실행]
//   ./videorec                      640x480으로 record.avi 녹화
//   ./videorec 1280x720             해상도 지정 (과제 4)
//   ./videorec -o normal.avi        저장할 파일 이름 지정 (과제 5에서 정상 종료본을 따로 보관)
//   ffprobe record.avi              녹화 결과 확인 (과제 3)
//
// [빌드] (src/lab_06 폴더에서)
//   make videorec
// =============================================================================

#include <cstdio>
#include <ctime>  // clock_gettime()

#include "../common/signal_stop.hpp"  // Ctrl+C로 녹화를 끝낸다.
#include "avi_writer.hpp"             // AVI 파일 기록
#include "v4l2_capture.hpp"           // 6-A와 함께 쓰는 웹캠 준비 코드

namespace {
    constexpr const char* kOutPath = "record.avi";

    // 현재 시각을 밀리초 단위로 돌려준다. CLOCK_MONOTONIC은 시스템 시각을 바꿔도
    // 뒤로 가지 않아서 경과 시간을 재기에 알맞다.
    long NowMillis() {
        timespec ts;
        clock_gettime(CLOCK_MONOTONIC, &ts);
        return ts.tv_sec * 1000L + ts.tv_nsec / 1000000L;
    }
}  // namespace

int main(int argc, char* argv[]) {
    capture::Options options = capture::ParseOptions(argc, argv);
    const char* out_path = options.out_path != nullptr ? options.out_path : kOutPath;

    // 1) 준비 + 2) 머리말
    const int fd = ::open(capture::kDevice, O_RDWR);
    int type = V4L2_BUF_TYPE_VIDEO_CAPTURE;
    AviWriter avi(out_path);
    capture::SaturationBackup saturation;
    if (fd < 0 || !InstallStopHandler() || !capture::SetFormat(fd, &options.width, &options.height) ||
        (options.min_saturation && !capture::SetMinSaturation(fd, &saturation)) ||
        !capture::MapBuffers(fd) || !avi.ok() || !avi.WriteHeader(options.width, options.height) ||
        ::ioctl(fd, VIDIOC_STREAMON, &type) < 0) {
        std::fprintf(stderr, "cannot start %s or create %s\n", capture::kDevice, out_path);
        if (fd >= 0) {
            capture::RestoreSaturation(fd, saturation);
            capture::UnmapBuffers();
            ::close(fd);
        }
        return 1;
    }
    std::printf("recording %s at %ux%u MJPEG. Ctrl-C to finish\n", out_path, options.width, options.height);
    std::fflush(stdout);

    // 3) 녹화: 꺼내고, 쓰고, 돌려준다.
    const long started = NowMillis();
    while (!StopRequested()) {
        unsigned int size = 0;
        const int index = capture::Grab(fd, &size);
        if (index < 0) break;  // Ctrl+C
        const unsigned char* frame = static_cast<const unsigned char*>(capture::g_buffers[index]);
        if (!avi.WriteFrame(frame, size) || !capture::Requeue(fd, index)) break;

        // 15프레임마다(약 0.5초) 같은 줄에 진행 상황을 다시 그린다.
        if (avi.frames() % 15 == 0) {
            std::printf("\r%ld frames, %.1f s", avi.frames(), static_cast<double>(NowMillis() - started) / 1000.0);
            std::fflush(stdout);
        }
    }

    // 4) 마감: 녹화 시간을 재고, 캡처를 멈춘 뒤 파일을 마무리한다.
    const double seconds = static_cast<double>(NowMillis() - started) / 1000.0;
    ::ioctl(fd, VIDIOC_STREAMOFF, &type);
    // Ctrl+C가 정상적인 끝이라서, 여기서 인덱스와 크기를 꼭 채워야 재생할 수 있는 파일이 된다.
    const bool finalised = avi.Finalise(seconds);
    capture::RestoreSaturation(fd, saturation);
    capture::UnmapBuffers();
    ::close(fd);
    if (!finalised) {
        std::fprintf(stderr, "\ncannot finalise %s -- the file is unplayable\n", out_path);
        return 1;
    }

    std::printf("\nwrote %s: %ld frames in %.1f s (%.1f fps)\n", out_path, avi.frames(), seconds,
                seconds > 0.0 ? static_cast<double>(avi.frames()) / seconds : 0.0);
    return 0;
}
