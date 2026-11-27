/**
 * pcm-processor.js — AudioWorklet processor for real-time PCM extraction
 *
 * This runs in the AudioWorklet thread (separate from main JS thread).
 * It receives audio frames from the Web Audio graph and posts them
 * back to the main thread as Int16Array chunks.
 *
 * Loaded via: audioContext.audioWorklet.addModule('/js/pcm-processor.js')
 * Used via:   new AudioWorkletNode(audioContext, 'pcm-processor')
 */

class PCMProcessor extends AudioWorkletProcessor {
  constructor() {
    super();
    this._buffer = [];
    this._bufferSize = 1600; // ~100ms at 16kHz
  }

  process(inputs) {
    const input = inputs[0];
    if (!input || !input[0]) return true;

    const channelData = input[0]; // Float32Array, length 128

    // Convert Float32 → Int16 and accumulate
    for (let i = 0; i < channelData.length; i++) {
      const s = Math.max(-1, Math.min(1, channelData[i]));
      this._buffer.push(s < 0 ? s * 0x8000 : s * 0x7FFF);
    }

    // Flush buffer when we have enough samples
    while (this._buffer.length >= this._bufferSize) {
      const chunk = new Int16Array(this._buffer.splice(0, this._bufferSize));
      this.port.postMessage(chunk, [chunk.buffer]);
    }

    return true; // keep processor alive
  }
}

registerProcessor('pcm-processor', PCMProcessor);
