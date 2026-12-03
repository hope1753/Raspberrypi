# bench/compare.py --real-model 결과 (Raspberry Pi 4, 2026-12-01)

- run1: 빌드 직후 실행 (시작 56.9℃)
- repeat1, repeat2: --skip-build, 50℃ 아래로 식힌 뒤 실행 (시작 49.1℃, 49.6℃)

---

## run1

### mep-cctv: three-mode comparison

| Mode | Backend | SIMD | Video mean (ms) | Audio mean (ms) | Peak RSS (MB) | libcctv (KB) |
|------|---------|------|-----------------|-----------------|---------------|--------------|
| onnx | onnx | OFF | 125.75 | 0.10 | 76.8 | 72.5 |
| native | native | ON | 128.47 | 0.10 | 87.5 | 18286.5 |

## Verdict

- **Fastest video:** onnx
- **Lowest memory:** onnx
- **Smallest library:** onnx

## How to read this

- Both modes run the same YOLOv8n at the same input size and get
  the whole CPU, so the difference is purely how the model is
  executed: an inference runtime interpreting a graph, versus
  compiled machine code.
- Latency is milliseconds per inference call, measured in a tight
  loop with no camera and no JPEG encoding. It is NOT the frame rate
  the CCTV runs at -- that is capped by the webcam, typically 30/s.
  Divide 1000 by the figure if you want a rate.
- Peak RSS is the whole benchmark process, so it includes the
  Python interpreter -- compare modes against each other, not
  against an absolute budget.
- onnx loads a .onnx file and ONNX Runtime at run time; native
  loads neither, which is why their libcctv sizes differ so much.
- The order of the rows is not a ranking. Read the Verdict for that.

---

## repeat1

### mep-cctv: three-mode comparison

| Mode | Backend | SIMD | Video mean (ms) | Audio mean (ms) | Peak RSS (MB) | libcctv (KB) |
|------|---------|------|-----------------|-----------------|---------------|--------------|
| onnx | onnx | OFF | 128.29 | 0.10 | 76.7 | 72.5 |
| native | native | ON | 128.20 | 0.10 | 87.5 | 18286.5 |

## Verdict

- **Fastest video:** native
- **Lowest memory:** onnx
- **Smallest library:** onnx

## How to read this

- Both modes run the same YOLOv8n at the same input size and get
  the whole CPU, so the difference is purely how the model is
  executed: an inference runtime interpreting a graph, versus
  compiled machine code.
- Latency is milliseconds per inference call, measured in a tight
  loop with no camera and no JPEG encoding. It is NOT the frame rate
  the CCTV runs at -- that is capped by the webcam, typically 30/s.
  Divide 1000 by the figure if you want a rate.
- Peak RSS is the whole benchmark process, so it includes the
  Python interpreter -- compare modes against each other, not
  against an absolute budget.
- onnx loads a .onnx file and ONNX Runtime at run time; native
  loads neither, which is why their libcctv sizes differ so much.
- The order of the rows is not a ranking. Read the Verdict for that.

---

## repeat2

### mep-cctv: three-mode comparison

| Mode | Backend | SIMD | Video mean (ms) | Audio mean (ms) | Peak RSS (MB) | libcctv (KB) |
|------|---------|------|-----------------|-----------------|---------------|--------------|
| onnx | onnx | OFF | 124.71 | 0.10 | 76.3 | 72.5 |
| native | native | ON | 128.30 | 0.10 | 87.5 | 18286.5 |

## Verdict

- **Fastest video:** onnx
- **Lowest memory:** onnx
- **Smallest library:** onnx

## How to read this

- Both modes run the same YOLOv8n at the same input size and get
  the whole CPU, so the difference is purely how the model is
  executed: an inference runtime interpreting a graph, versus
  compiled machine code.
- Latency is milliseconds per inference call, measured in a tight
  loop with no camera and no JPEG encoding. It is NOT the frame rate
  the CCTV runs at -- that is capped by the webcam, typically 30/s.
  Divide 1000 by the figure if you want a rate.
- Peak RSS is the whole benchmark process, so it includes the
  Python interpreter -- compare modes against each other, not
  against an absolute budget.
- onnx loads a .onnx file and ONNX Runtime at run time; native
  loads neither, which is why their libcctv sizes differ so much.
- The order of the rows is not a ranking. Read the Verdict for that.

