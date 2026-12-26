/* Runs on the browser's audio thread: turns the microphone into 20 ms frames of
   16 kHz, 16-bit samples and hands them to the page. Browsers that cannot open the
   microphone at 16 kHz are resampled here: each output sample is the average of the
   input samples it covers, which also softens frequencies that would alias. */
class MicFrames extends AudioWorkletProcessor {
  constructor() {
    super();
    this.frame = new Int16Array(320);
    this.filled = 0;
    this.step = sampleRate / 16000;
    this.sum = 0;
    this.count = 0;
    this.left = this.step;
  }

  push(value) {
    const s = Math.max(-1, Math.min(1, value));
    this.frame[this.filled++] = s < 0 ? s * 32768 : s * 32767;
    if (this.filled === 320) {
      this.port.postMessage(this.frame, [this.frame.buffer]);
      this.frame = new Int16Array(320);
      this.filled = 0;
    }
  }

  process(inputs) {
    const input = inputs[0] && inputs[0][0];
    if (!input) return true;
    if (this.step === 1) {
      for (let i = 0; i < input.length; i++) this.push(input[i]);
      return true;
    }
    for (let i = 0; i < input.length; i++) {
      this.sum += input[i];
      this.count += 1;
      this.left -= 1;
      if (this.left <= 0) {
        this.push(this.sum / this.count);
        this.sum = 0;
        this.count = 0;
        this.left += this.step;
      }
    }
    return true;
  }
}
registerProcessor("mic-frames", MicFrames);
