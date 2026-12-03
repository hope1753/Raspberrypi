// =============================================================================
// 실습 6-B: MJPEG 프레임을 AVI 파일로 기록하는 클래스
//
// [AVI 파일의 구조] 실습 5의 WAV처럼 "태그 4바이트 + 크기 4바이트 + 내용" 덩어리(청크)를
// 이어 붙인 RIFF 형식이다. WAV보다 한 단계 더 겹쳐 있다.
//
//   RIFF "AVI "
//   ├── LIST "hdrl"       머리말
//   │   ├── "avih"        주 헤더: 프레임 간격, 프레임 수, 해상도
//   │   └── LIST "strl"   스트림 1개
//   │       ├── "strh"    스트림 헤더: MJPG, 프레임률, 길이
//   │       └── "strf"    스트림 형식: 해상도, 압축 방식
//   ├── LIST "movi"       프레임들
//   │   └── "00dc" ...    프레임 하나당 청크 하나
//   └── "idx1"            인덱스: 모든 프레임의 위치와 크기
//
// [크기를 나중에 채우는 이유]
//   프레임 수와 파일 크기는 녹화가 끝나야 알 수 있다. 그래서 0으로 써 두고 위치를 기억해 두었다가,
//   Finalise()에서 돌아가 실제 값으로 덮어쓴다(되메우기). 실습 5의 WAV와 같은 방식이다.
//   kill -9처럼 강제로 끝나면 이 단계가 실행되지 않아 인덱스가 없고 크기가 0인 파일이 남는다.
//
// 이 클래스는 V4L2와 관계없이 바이트만 다루므로, PC에서도 따로 시험할 수 있다.
// =============================================================================
#ifndef MEP_LAB06_AVI_WRITER_HPP_
#define MEP_LAB06_AVI_WRITER_HPP_

#include <cstdint>  // std::uint16_t, std::uint32_t
#include <cstdio>   // fopen(), fwrite(), fseek(), ftell()
#include <vector>   // 인덱스를 모아 둘 목록

class AviWriter {
public:
    // 실제 프레임률을 재기 전까지 헤더에 임시로 쓰는 값
    static constexpr double kNominalFps = 30.0;

    explicit AviWriter(const char* path) : file_(std::fopen(path, "wb")), frames_(0), max_frame_(0) {}

    ~AviWriter() {
        if (file_ != nullptr) std::fclose(file_);
    }

    // 파일 핸들이 두 번 닫히지 않도록 복사를 막는다.
    AviWriter(const AviWriter&) = delete;
    AviWriter& operator=(const AviWriter&) = delete;

    bool ok() const { return file_ != nullptr; }
    long frames() const { return frames_; }

    // 머리말을 쓴다. 녹화가 끝나야 알 수 있는 값은 0으로 쓰고 위치를 기억해 둔다.
    bool WriteHeader(unsigned int width, unsigned int height) {
        if (file_ == nullptr) return false;
        if (!Tag("RIFF")) return false;
        riff_size_pos_ = std::ftell(file_);
        if (!U32(0) || !Tag("AVI ")) return false;

        // hdrl 안의 청크 크기는 모두 고정이라 미리 계산해서 쓴다. (= 192바이트)
        if (!Tag("LIST") || !U32(4 + 8 + 56 + 4 + 8 + 8 + 56 + 8 + 40) || !Tag("hdrl")) return false;

        // avih: 주 헤더 (56바이트)
        if (!Tag("avih") || !U32(56)) return false;
        avih_pos_ = std::ftell(file_);
        const std::uint32_t frame_delay = static_cast<std::uint32_t>(1000000.0 / kNominalFps);
        if (!U32(frame_delay) ||   // 프레임 간격(us), 나중에 측정값으로 교체
            !U32(0) ||             // 초당 최대 바이트, 나중에 채움
            !U32(0) ||             // 패딩 단위
            !U32(0x00000010) ||    // AVIF_HASINDEX: 파일 끝에 idx1 인덱스가 있음
            !U32(0) ||             // 총 프레임 수, 나중에 채움
            !U32(0) ||             // 시작 프레임
            !U32(1) ||             // 스트림 수: 영상 1개
            !U32(0) ||             // 권장 버퍼 크기, 나중에 채움
            !U32(width) || !U32(height) || !U32(0) || !U32(0) || !U32(0) || !U32(0)) {
            return false;
        }

        // strh: 스트림 헤더 (56바이트)
        if (!Tag("LIST") || !U32(4 + 8 + 56 + 8 + 40) || !Tag("strl")) return false;
        if (!Tag("strh") || !U32(56)) return false;
        strh_pos_ = std::ftell(file_);
        if (!Tag("vids") || !Tag("MJPG") || !U32(0) ||        // 영상, MJPEG, 플래그
            !U16(0) || !U16(0) ||                             // 우선순위, 언어
            !U32(0) ||                                        // 시작 프레임
            !U32(1) ||                                        // scale
            !U32(static_cast<std::uint32_t>(kNominalFps)) ||  // rate (프레임률 = rate / scale), 나중에 교체
            !U32(0) ||                                        // 시작 위치
            !U32(0) ||                                        // 프레임 수, 나중에 채움
            !U32(0) ||                                        // 권장 버퍼 크기, 나중에 채움
            !U32(0xFFFFFFFFu) ||                              // 품질: 기본값
            !U32(0) ||                                        // 표본 크기: 가변
            !U16(0) || !U16(0) || !U16(static_cast<std::uint16_t>(width)) ||
            !U16(static_cast<std::uint16_t>(height))) {       // 표시 영역
            return false;
        }

        // strf: 스트림 형식 (40바이트, 비트맵 정보)
        if (!Tag("strf") || !U32(40)) return false;
        if (!U32(40) || !U32(width) || !U32(height) || !U16(1) || !U16(24) || !Tag("MJPG") ||
            !U32(width * height * 3) || !U32(0) || !U32(0) || !U32(0) || !U32(0)) {
            return false;
        }

        // movi: 프레임이 들어갈 목록. 크기는 나중에 채운다.
        if (!Tag("LIST")) return false;
        movi_size_pos_ = std::ftell(file_);
        if (!U32(0) || !Tag("movi")) return false;
        movi_start_ = std::ftell(file_);  // "movi" 태그 바로 뒤. 인덱스 위치의 기준이다.
        return true;
    }

    // 프레임 하나를 "00dc" 청크로 기록하고, 인덱스에 쓸 위치와 크기를 모아 둔다.
    bool WriteFrame(const unsigned char* data, unsigned int size) {
        if (file_ == nullptr || data == nullptr || size == 0) return false;
        const long pos = std::ftell(file_);
        if (!Tag("00dc") || !U32(size)) return false;
        if (std::fwrite(data, 1, size, file_) != size) return false;
        // 모든 청크는 짝수 위치에서 시작해야 한다. 길이가 홀수면 0 한 바이트를 덧붙인다.
        // (이 바이트는 청크 크기에 넣지 않는다.)
        if ((size % 2) != 0) {
            const unsigned char pad = 0;
            if (std::fwrite(&pad, 1, 1, file_) != 1) return false;
        }
        // 인덱스의 위치는 "movi" 태그 자체를 기준으로 센다. 첫 프레임은 4가 된다.
        index_.push_back(static_cast<std::uint32_t>(pos - movi_start_ + 4));
        sizes_.push_back(size);
        if (size > max_frame_) max_frame_ = size;
        ++frames_;
        return true;
    }

    // 녹화를 마무리한다: 인덱스를 붙이고, 0으로 남겨 둔 칸을 모두 실제 값으로 채운다.
    // seconds는 실제 녹화 시간이다. 프레임률은 가정하지 않고 "프레임 수 / 녹화 시간"으로 잰다.
    bool Finalise(double seconds) {
        if (file_ == nullptr || frames_ == 0) return false;
        const long movi_end = std::ftell(file_);

        // idx1: 프레임마다 태그, 플래그, 위치, 크기 (16바이트)
        if (!Tag("idx1") || !U32(static_cast<std::uint32_t>(frames_) * 16)) return false;
        for (long i = 0; i < frames_; ++i) {
            // AVIIF_KEYFRAME: 혼자서 디코딩할 수 있는 프레임. MJPEG은 모든 프레임이 해당한다.
            if (!Tag("00dc") || !U32(0x00000010) || !U32(index_[static_cast<size_t>(i)]) ||
                !U32(sizes_[static_cast<size_t>(i)])) {
                return false;
            }
        }
        const long file_end = std::ftell(file_);

        // 측정한 프레임률. 카메라가 실제로 24fps로 보냈다면 파일에도 24라고 써야 재생 속도가 맞다.
        const double fps = seconds > 0.0 ? static_cast<double>(frames_) / seconds : kNominalFps;
        const std::uint32_t us_per_frame = static_cast<std::uint32_t>(1000000.0 / (fps > 0.0 ? fps : 1.0));
        const std::uint32_t bytes_per_sec = static_cast<std::uint32_t>(max_frame_ * fps);

        return Patch(riff_size_pos_, static_cast<std::uint32_t>(file_end - 8)) &&
               Patch(movi_size_pos_, static_cast<std::uint32_t>(movi_end - movi_start_ + 4)) &&
               Patch(avih_pos_, us_per_frame) &&                                // 프레임 간격
               Patch(avih_pos_ + 4, bytes_per_sec) &&                           // 초당 최대 바이트
               Patch(avih_pos_ + 16, static_cast<std::uint32_t>(frames_)) &&    // 총 프레임 수
               Patch(avih_pos_ + 28, max_frame_) &&                             // 권장 버퍼 크기
               Patch(strh_pos_ + 24, static_cast<std::uint32_t>(fps + 0.5)) &&  // 프레임률 (정수로 반올림)
               Patch(strh_pos_ + 32, static_cast<std::uint32_t>(frames_)) &&    // 프레임 수
               Patch(strh_pos_ + 36, max_frame_) &&                             // 권장 버퍼 크기
               std::fflush(file_) == 0;
    }

private:
    bool Tag(const char* four) { return std::fwrite(four, 1, 4, file_) == 4; }

    // RIFF의 숫자는 모두 리틀 엔디언이라, 작은 자리 바이트부터 하나씩 쓴다. (실습 5와 같은 이유)
    bool U32(std::uint32_t v) {
        const unsigned char b[4] = {static_cast<unsigned char>(v & 0xFF),
                                    static_cast<unsigned char>((v >> 8) & 0xFF),
                                    static_cast<unsigned char>((v >> 16) & 0xFF),
                                    static_cast<unsigned char>((v >> 24) & 0xFF)};
        return std::fwrite(b, 1, 4, file_) == 4;
    }

    bool U16(std::uint16_t v) {
        const unsigned char b[2] = {static_cast<unsigned char>(v & 0xFF), static_cast<unsigned char>((v >> 8) & 0xFF)};
        return std::fwrite(b, 1, 2, file_) == 2;
    }

    // 기억해 둔 위치로 가서 0으로 써 둔 칸을 덮어쓴다.
    bool Patch(long position, std::uint32_t value) {
        return std::fseek(file_, position, SEEK_SET) == 0 && U32(value);
    }

    std::FILE* file_;
    long frames_;
    std::uint32_t max_frame_;   // 가장 큰 프레임 크기 (권장 버퍼 크기 칸에 쓴다)
    long riff_size_pos_ = 0;    // 나중에 채울 칸들의 위치
    long avih_pos_ = 0;
    long strh_pos_ = 0;
    long movi_size_pos_ = 0;
    long movi_start_ = 0;
    std::vector<std::uint32_t> index_;  // idx1에 쓸 프레임 위치
    std::vector<std::uint32_t> sizes_;  // idx1에 쓸 프레임 크기
};

#endif  // MEP_LAB06_AVI_WRITER_HPP_
