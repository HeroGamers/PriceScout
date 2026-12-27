<script>
  import { translate } from "./language.svelte.js";
  import { onMount } from "svelte";
  let { url } = $props();
  let canvas = $state();
  let failed = $state(false);
  // Works on the home network, without contacting any QR service.
  onMount(() => {
    let cancelled = false;
    import("@zxing/library")
      .then(({ QRCodeWriter, BarcodeFormat, EncodeHintType }) => {
        if (cancelled) return;
        const bits = new QRCodeWriter().encode(
          url,
          BarcodeFormat.QR_CODE,
          0,
          0,
          new Map([[EncodeHintType.ERROR_CORRECTION, "M"]]),
        );
        const n = bits.getWidth();
        const scale = Math.max(4, Math.ceil(220 / n));
        canvas.width = canvas.height = n * scale;
        const pen = canvas.getContext("2d");
        pen.fillStyle = "white";
        pen.fillRect(0, 0, n * scale, n * scale);
        pen.fillStyle = "#102e24";
        for (let y = 0; y < n; y++)
          for (let x = 0; x < n; x++) {
            if (bits.get(x, y))
              pen.fillRect(x * scale, y * scale, scale, scale);
          }
      })
      .catch(() => {
        failed = true;
      });
    return () => {
      cancelled = true;
    };
  });
</script>

<section class="to-phone" aria-label={translate("Åbn på telefonen")}>
  <strong>{translate("Åbn på telefonen")}</strong>
  {#if !failed}
    <canvas bind:this={canvas} aria-label={translate("QR-kode til PriceScout")}
    ></canvas>
  {/if}
  <p>
    {failed
      ? translate("Åbn linket")
      : translate("Scan koden med telefonens kamera")}
    {translate("på samme Wi-Fi, mens computeren er tændt.")}
  </p>
  <input
    aria-label={translate("Link til telefonen")}
    readonly
    value={url}
    onfocus={(e) => e.currentTarget.select()}
  />
</section>

<style>
  .to-phone {
    padding: 14px;
    border-radius: 16px;
    background: var(--light);
    text-align: center;
    font-size: 14px;
    margin: 10px 0 16px;
  }
  canvas {
    display: block;
    max-width: 100%;
    height: auto;
    margin: 8px auto;
    background: white;
    border-radius: 10px;
    image-rendering: pixelated;
  }
  p {
    font-size: 13px;
    margin: 6px 0;
  }
  input {
    width: 100%;
    padding: 10px 8px;
    border: 1px solid var(--line);
    border-radius: 8px;
    color: var(--green);
    font-size: 13px;
  }
</style>
