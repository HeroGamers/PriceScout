// Image bytes and OCR results stay in this document and its local worker.
export async function readReceipt(file, signal, progress) {
  if (
    file.size > 15 * 1024 * 1024 ||
    !/^image\/(?:png|jpeg|webp|heic|heif)$/.test(file.type)
  )
    throw new Error("format");
  const source = await createImageBitmap(file);
  const canvas = document.createElement("canvas");
  try {
    const scale = Math.min(1.7, 1700 / source.width, 3900 / source.height);
    canvas.width = Math.max(1, Math.round(source.width * scale));
    canvas.height = Math.max(1, Math.round(source.height * scale));
    const ctx = canvas.getContext("2d", { alpha: false });
    ctx.fillStyle = "white";
    ctx.fillRect(0, 0, canvas.width, canvas.height);
    ctx.filter = "grayscale(1) contrast(125%)";
    ctx.drawImage(source, 0, 0, canvas.width, canvas.height);
  } finally {
    source.close();
  }
  signal.throwIfAborted();
  const { createWorker, OEM, PSM } = await import("tesseract.js");
  signal.throwIfAborted();
  const path = location.origin + "/receipt-ocr";
  const worker = await createWorker("dan", OEM.LSTM_ONLY, {
    workerPath: path + "/worker.min.js",
    workerBlobURL: false,
    corePath: path,
    langPath: path,
    cacheMethod: "none",
    errorHandler: () => {},
    logger: (event) => {
      if (!signal.aborted && event.status === "recognizing text")
        progress(Math.round(100 * event.progress));
    },
  });
  const cancel = () => worker.terminate();
  try {
    signal.throwIfAborted();
    signal.addEventListener("abort", cancel, { once: true });
    await worker.setParameters({
      tessedit_pageseg_mode: PSM.SINGLE_BLOCK,
      preserve_interword_spaces: "1",
    });
    const { data } = await worker.recognize(canvas);
    return data.text;
  } finally {
    signal.removeEventListener("abort", cancel);
    await worker.terminate();
  }
}
