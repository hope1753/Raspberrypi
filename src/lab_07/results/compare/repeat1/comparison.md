# mep-cctv: three-mode comparison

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
