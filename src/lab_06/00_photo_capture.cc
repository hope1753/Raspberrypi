// =============================================================================
// 실습 6-A: 웹캠으로 사진 한 장 찍기
//
// [동작 순서]
//   1) 준비  : 장치 열기 -> MJPEG 형식 설정 -> 버퍼 매핑 -> 캡처 시작(STREAMON)
//   2) 워밍업: Ctrl+C를 누를 때까지 프레임을 받자마자 버린다.
//              카메라의 자동 노출과 화이트 밸런스가 자리를 잡는 데 1~2초가 걸리기 때문이다.
//   3) 셔터  : Ctrl+C를 누르면, 처음부터 끝까지 온전한 JPEG 프레임이 올 때까지 최대 15번 다시 받는다.
//   4) 저장  : MJPEG 프레임 하나가 곧 JPEG 사진이므로 그대로 파일에 쓴다.
//
// [실행]
//   ./photo                          640x480으로 photo.jpg 저장
//   ./photo -o quick.jpg             저장할 파일 이름 지정 (과제 2)
//   ./photo 1280x720 -o hd.jpg       해상도 지정 (과제 4)
//   ./photo --min-saturation -o gray.jpg   채도를 최소로 촬영 (과제 6)
//
// [빌드] (src/lab_06 폴더에서) 링크할 라이브러리가 없다. V4L2는 커널 기능이다.
//   make photo
// =============================================================================

#include <cstdio>

#include "../common/signal_stop.hpp"  // Ctrl+C를 셔터로 쓴다.
#include "v4l2_capture.hpp"           // 6-B와 함께 쓰는 웹캠 준비 코드

namespace {
    constexpr const char* kOutPath = "photo.jpg";
    constexpr int kMaxAttempts = 15;  // 온전한 프레임을 찾을 최대 시도 횟수
}  // namespace

// 프레임이 온전한 JPEG인지 양 끝 표식으로 확인한다.
//   JPEG 파일은 FF D8(SOI, 시작)로 시작해서 FF D9(EOI, 끝)로 끝난다.
// USB 전송 중 문제가 생기면 끝이 잘린 프레임이 그대로 넘어올 수 있다. 그런 프레임을 저장하면
// 뷰어에서 열리지 않거나 아래쪽이 깨져 보인다.
bool IsCompleteJpeg(const unsigned char* data, unsigned int size) {
    if (data == nullptr || size < 4) return false;
    return data[0] == 0xFF && data[1] == 0xD8 && data[size - 2] == 0xFF && data[size - 1] == 0xD9;
}

int main(int argc, char* argv[]) {
    capture::Options options = capture::ParseOptions(argc, argv);
    const char* out_path = options.out_path != nullptr ? options.out_path : kOutPath;

    // 1) 준비
    const int fd = ::open(capture::kDevice, O_RDWR);
    int type = V4L2_BUF_TYPE_VIDEO_CAPTURE;
    capture::SaturationBackup saturation;
    if (fd < 0 || !InstallStopHandler() || !capture::SetFormat(fd, &options.width, &options.height) ||
        (options.min_saturation && !capture::SetMinSaturation(fd, &saturation)) ||  // 과제 6: STREAMON 전에 설정
        !capture::MapBuffers(fd) || ::ioctl(fd, VIDIOC_STREAMON, &type) < 0) {
        std::fprintf(stderr, "cannot start %s -- is the webcam plugged in?\n", capture::kDevice);
        if (fd >= 0) {
            capture::RestoreSaturation(fd, saturation);
            capture::UnmapBuffers();
            ::close(fd);
        }
        return 1;
    }

    // 2) 워밍업: 받은 프레임을 바로 돌려주기만 한다.
    std::printf("warming up at %ux%u. Ctrl-C takes the photo\n", options.width, options.height);
    std::fflush(stdout);
    long seen = 0;  // 버린 프레임 수
    unsigned int size = 0;
    int index = -1;
    while (!StopRequested()) {
        index = capture::Grab(fd, &size);
        if (index < 0) break;  // Ctrl+C가 오면 기다리던 DQBUF가 깨어나 여기로 온다.
        ++seen;
        if (!capture::Requeue(fd, index)) break;
    }

    // 3) 셔터: Ctrl+C를 누른 순간 받은 프레임은 잘린 경우가 많아서, 온전한 것이 올 때까지 다시 받는다.
    const unsigned char* frame = nullptr;
    int rejected = 0;  // 잘려서 버린 프레임 수
    for (int attempt = 0; attempt < kMaxAttempts && frame == nullptr; ++attempt) {
        index = capture::Grab(fd, &size);
        if (index < 0) break;
        const unsigned char* candidate = static_cast<const unsigned char*>(capture::g_buffers[index]);
        if (IsCompleteJpeg(candidate, size)) {
            frame = candidate;  // 저장이 끝날 때까지 돌려주지 않아서, 드라이버가 덮어쓰지 않는다.
        } else {
            ++rejected;
            // 불합격 버퍼도 꼭 돌려줘야 한다. 안 그러면 4번 만에 빈 버퍼가 바닥나 멈춘다.
            if (!capture::Requeue(fd, index)) break;
        }
    }

    // 4) 저장: 바이트 그대로 쓴다. 버퍼 전체(length)가 아니라 실제 길이(bytesused)만큼만 쓴다.
    int status = 1;
    if (frame != nullptr) {
        std::FILE* file = std::fopen(out_path, "wb");
        if (file != nullptr && std::fwrite(frame, 1, size, file) == size) {
            status = std::fclose(file) == 0 ? 0 : 1;
            std::printf("\nwrote %s (%u bytes, %ux%u) after %ld warm-up frames", out_path, size,
                        options.width, options.height, seen);
            if (rejected > 0) std::printf(", %d cut frames skipped", rejected);
            std::printf("\n");
        } else {
            if (file != nullptr) std::fclose(file);
            std::fprintf(stderr, "\ncannot write %s\n", out_path);
        }
    } else {
        std::fprintf(stderr, "\nno intact frame -- check the USB link\n");
    }

    // 5) 정리: 캡처를 멈추고, 매핑을 풀고, 장치를 닫는다.
    ::ioctl(fd, VIDIOC_STREAMOFF, &type);
    capture::RestoreSaturation(fd, saturation);  // 과제 6에서 바꾼 채도를 원래대로
    capture::UnmapBuffers();
    ::close(fd);
    return status;
}
