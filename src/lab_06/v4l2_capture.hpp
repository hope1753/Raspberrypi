// =============================================================================
// 실습 6: 사진(6-A)과 영상(6-B)이 함께 쓰는 웹캠 준비 코드
//
// [V4L2란?]
//   리눅스에서 웹캠을 다루는 표준 방법이다. 카메라는 /dev/video0 같은 파일로 보이고,
//   open()으로 연 뒤 ioctl()에 "요청 번호 + 구조체"를 넘겨서 하나씩 설정한다.
//
// [버퍼를 주고받는 방식 (Streaming I/O)]
//   드라이버가 사진을 담을 버퍼 여러 개를 만들고, 프로그램은 그 버퍼를 mmap()으로
//   자기 주소에 연결해 둔다. 그다음에는 데이터를 복사하지 않고 "몇 번 버퍼" 번호만 주고받는다.
//     QBUF  : 빈 버퍼를 드라이버에게 넘김 ("여기에 채워 줘")
//     DQBUF : 채워진 버퍼를 돌려받음 ("다 채웠어, 0번이야")
//   다 쓴 버퍼를 다시 QBUF하지 않으면 드라이버가 채울 빈 버퍼가 없어서 다음 DQBUF가 멈춘다.
//
// [MJPEG을 쓰는 이유]
//   카메라가 프레임마다 JPEG로 압축해서 보낸다. 640x480 기준 비압축(YUYV)은 초당 약 18MB,
//   MJPEG은 약 1MB라 USB 대역폭을 크게 아낀다. 또 프레임 하나가 곧 JPEG 사진이라
//   사진 저장은 그냥 바이트 복사로 끝난다.
// =============================================================================
#ifndef MEP_LAB06_V4L2_CAPTURE_HPP_
#define MEP_LAB06_V4L2_CAPTURE_HPP_

#include <fcntl.h>               // open()
#include <linux/videodev2.h>     // V4L2 구조체, 요청 번호, 형식 상수
#include <sys/ioctl.h>           // ioctl()
#include <sys/mman.h>            // mmap(), munmap()
#include <unistd.h>              // close()

#include <cstdio>   // printf()
#include <cstdlib>  // strtoul()
#include <cstring>  // memset(), strcmp()

namespace capture {

constexpr const char* kDevice = "/dev/video0";
constexpr unsigned int kBufferCount = 4;  // 드라이버에 요청할 버퍼 수

// 매핑한 버퍼의 주소와 길이. 끝낼 때 munmap()에 필요하다.
void* g_buffers[kBufferCount] = {nullptr};
size_t g_lengths[kBufferCount] = {0};

// 실행 옵션 (과제용)
//   1280x720            해상도 지정 (과제 4)
//   -o 파일이름          저장할 파일 이름 (과제 2, 6에서 사진을 따로 저장할 때)
//   --min-saturation    채도를 최솟값으로 바꿔 촬영하고, 끝나면 원래 값으로 되돌림 (과제 6)
struct Options {
    unsigned int width = 640;
    unsigned int height = 480;
    const char* out_path = nullptr;  // nullptr이면 프로그램의 기본 이름을 쓴다.
    bool min_saturation = false;
};

inline Options ParseOptions(int argc, char* argv[]) {
    Options options;
    for (int i = 1; i < argc; ++i) {
        unsigned int w = 0;
        unsigned int h = 0;
        if (std::strcmp(argv[i], "-o") == 0 && i + 1 < argc) {
            options.out_path = argv[++i];
        } else if (std::strcmp(argv[i], "--min-saturation") == 0) {
            options.min_saturation = true;
        } else if (std::sscanf(argv[i], "%ux%u", &w, &h) == 2 && w > 0 && h > 0) {
            options.width = w;
            options.height = h;
        } else {
            std::fprintf(stderr, "ignored option: %s\n", argv[i]);
        }
    }
    return options;
}

// 해상도와 MJPEG 형식을 요청한다.
// 드라이버는 지원하지 않는 값을 가까운 값으로 바꿔서 돌려주므로, 실제 적용된 해상도를
// width, height에 다시 넣어 준다. (슬라이드 코드는 형식만 확인하고 해상도는 확인하지 않는다.)
inline bool SetFormat(int fd, unsigned int* width, unsigned int* height) {
    v4l2_format format;
    std::memset(&format, 0, sizeof(format));
    format.type = V4L2_BUF_TYPE_VIDEO_CAPTURE;
    format.fmt.pix.width = *width;
    format.fmt.pix.height = *height;
    format.fmt.pix.pixelformat = V4L2_PIX_FMT_MJPEG;
    format.fmt.pix.field = V4L2_FIELD_ANY;
    if (::ioctl(fd, VIDIOC_S_FMT, &format) < 0) return false;
    if (format.fmt.pix.pixelformat != V4L2_PIX_FMT_MJPEG) return false;  // MJPEG을 지원하지 않는 카메라
    if (format.fmt.pix.width != *width || format.fmt.pix.height != *height) {
        std::printf("camera adjusted %ux%u to %ux%u\n", *width, *height,
                    format.fmt.pix.width, format.fmt.pix.height);
    }
    *width = format.fmt.pix.width;
    *height = format.fmt.pix.height;
    return true;
}

// 드라이버에 버퍼를 요청하고, 하나씩 내 주소에 연결(mmap)한 뒤 빈 버퍼로 넘긴다(QBUF).
inline bool MapBuffers(int fd) {
    v4l2_requestbuffers request;
    std::memset(&request, 0, sizeof(request));
    request.count = kBufferCount;
    request.type = V4L2_BUF_TYPE_VIDEO_CAPTURE;
    request.memory = V4L2_MEMORY_MMAP;
    // 드라이버는 요청과 다른 개수를 줄 수 있다. 2개보다 적으면 번갈아 쓸 수 없고,
    // 4개보다 많으면 g_buffers 배열에 다 담을 수 없어서 실패로 본다.
    if (::ioctl(fd, VIDIOC_REQBUFS, &request) < 0 || request.count < 2 || request.count > kBufferCount) {
        return false;
    }
    for (unsigned int i = 0; i < request.count; ++i) {
        v4l2_buffer buffer;
        std::memset(&buffer, 0, sizeof(buffer));
        buffer.type = V4L2_BUF_TYPE_VIDEO_CAPTURE;
        buffer.memory = V4L2_MEMORY_MMAP;
        buffer.index = i;
        if (::ioctl(fd, VIDIOC_QUERYBUF, &buffer) < 0) return false;  // 버퍼 길이와 위치 조회
        g_buffers[i] = ::mmap(nullptr, buffer.length, PROT_READ | PROT_WRITE, MAP_SHARED, fd,
                              static_cast<off_t>(buffer.m.offset));
        if (g_buffers[i] == MAP_FAILED) {
            g_buffers[i] = nullptr;
            return false;
        }
        g_lengths[i] = buffer.length;
        if (::ioctl(fd, VIDIOC_QBUF, &buffer) < 0) return false;  // 빈 버퍼로 넘긴다.
    }
    return true;
}

// 채워진 버퍼 하나를 꺼낸다(DQBUF). 버퍼 번호를 돌려주고, 실제 데이터 길이를 size에 넣는다.
// 실패하면 -1. 다 쓴 버퍼는 반드시 Requeue()로 돌려줘야 한다.
inline int Grab(int fd, unsigned int* size) {
    v4l2_buffer buffer;
    std::memset(&buffer, 0, sizeof(buffer));
    buffer.type = V4L2_BUF_TYPE_VIDEO_CAPTURE;
    buffer.memory = V4L2_MEMORY_MMAP;
    if (::ioctl(fd, VIDIOC_DQBUF, &buffer) < 0) return -1;  // Ctrl+C가 오면 여기서 깨어나 -1
    *size = buffer.bytesused;  // 버퍼 전체 크기(length)가 아니라 실제로 채워진 길이
    return static_cast<int>(buffer.index);
}

// 다 쓴 버퍼를 드라이버에게 다시 넘긴다(QBUF).
inline bool Requeue(int fd, int index) {
    v4l2_buffer buffer;
    std::memset(&buffer, 0, sizeof(buffer));
    buffer.type = V4L2_BUF_TYPE_VIDEO_CAPTURE;
    buffer.memory = V4L2_MEMORY_MMAP;
    buffer.index = static_cast<unsigned int>(index);
    return ::ioctl(fd, VIDIOC_QBUF, &buffer) >= 0;
}

// 매핑한 버퍼를 모두 해제한다.
inline void UnmapBuffers() {
    for (unsigned int i = 0; i < kBufferCount; ++i) {
        if (g_buffers[i] != nullptr) ::munmap(g_buffers[i], g_lengths[i]);
        g_buffers[i] = nullptr;
    }
}

// =============================================================================
// 과제 6: 채도(saturation) 조절
//   VIDIOC_QUERYCTRL로 범위를 확인하고, VIDIOC_G_CTRL로 지금 값을 읽어 두었다가,
//   VIDIOC_S_CTRL로 최솟값을 설정한다. 끝나면 RestoreSaturation()으로 원래 값으로 되돌린다.
// =============================================================================
struct SaturationBackup {
    bool changed = false;
    int original = 0;
};

inline bool SetMinSaturation(int fd, SaturationBackup* backup) {
    v4l2_queryctrl query;
    std::memset(&query, 0, sizeof(query));
    query.id = V4L2_CID_SATURATION;
    if (::ioctl(fd, VIDIOC_QUERYCTRL, &query) < 0 || (query.flags & V4L2_CTRL_FLAG_DISABLED)) {
        std::fprintf(stderr, "this camera has no saturation control\n");
        return false;
    }
    v4l2_control control;
    std::memset(&control, 0, sizeof(control));
    control.id = V4L2_CID_SATURATION;
    if (::ioctl(fd, VIDIOC_G_CTRL, &control) < 0) return false;
    backup->original = control.value;

    control.value = query.minimum;
    if (::ioctl(fd, VIDIOC_S_CTRL, &control) < 0) return false;
    backup->changed = true;
    std::printf("saturation %d -> %d (range %d..%d, default %d)\n", backup->original, query.minimum,
                query.minimum, query.maximum, query.default_value);
    return true;
}

inline void RestoreSaturation(int fd, const SaturationBackup& backup) {
    if (!backup.changed) return;
    v4l2_control control;
    std::memset(&control, 0, sizeof(control));
    control.id = V4L2_CID_SATURATION;
    control.value = backup.original;
    if (::ioctl(fd, VIDIOC_S_CTRL, &control) == 0) {
        std::printf("saturation restored to %d\n", backup.original);
    } else {
        std::fprintf(stderr, "could not restore saturation -- run: v4l2-ctl -d %s --set-ctrl=saturation=%d\n",
                     kDevice, backup.original);
    }
}

}  // namespace capture

#endif  // MEP_LAB06_V4L2_CAPTURE_HPP_
