<script>
  import { onMount } from "svelte";
  import { translate as t, dateLocale } from "./language.svelte.js";
  import { money } from "./search.js";
  import Receipt from "@lucide/svelte/icons/receipt";
  import Trash from "@lucide/svelte/icons/trash-2";
  import {
    parseReceipt,
    receiptAmount,
    kr,
    emptyDraft,
    emptyLine,
    editReceipt,
    reviewed,
    duplicate,
    totals,
    monthReport,
    validHistory,
  } from "./receipts.js";
  import { readReceipt } from "./receiptReader.js";

  let { today } = $props();
  const key = "ps-receipts";
  let history = $state.raw({ receipts: [], budget: 0 });
  let previous = null;
  let month = $state("");
  let budget = $state("");
  let draft = $state(null);
  let text = $state("");
  let editing = $state(-1);
  let busy = $state(false);
  let progress = $state(0);
  let failure = $state("");
  let hint = $state("");
  let blocked = $state(false);
  let controller;
  const report = $derived(monthReport(history.receipts, month));
  const entry = $derived(draft ? reviewed(draft) : null);
  const review = $derived(
    draft
      ? totals(
          draft.lines.map((row) => ({
            kind: row.kind,
            amount: receiptAmount(row.value) ?? 0,
          })),
        )
      : null,
  );
  const balance = $derived(
    draft && receiptAmount(draft.paid) != null
      ? receiptAmount(draft.paid) - review.paid
      : null,
  );
  const kinds = { goods: "Purchase", discount: "Discount", deposit: "Deposit" };
  const displayDay = (day) =>
    new Date(day + "T12:00:00").toLocaleDateString(dateLocale(), {
      day: "numeric",
      month: "short",
    });
  onMount(() => {
    month = today.slice(0, 7);
    try {
      previous = localStorage.getItem(key);
      if (previous !== null) {
        const value = JSON.parse(previous);
        if (!validHistory(value)) throw new Error();
        history = value;
        budget = value.budget ? kr(value.budget) : "";
      }
    } catch {
      blocked = true;
    }
    return () => controller?.abort();
  });
  function persist(value) {
    if (blocked || !validHistory(value)) return false;
    try {
      if (localStorage.getItem(key) !== previous) {
        failure = "Receipts changed in another tab. Reload before saving.";
        return false;
      }
      const saved =
        value.receipts.length || value.budget ? JSON.stringify(value) : null;
      if (saved === null) localStorage.removeItem(key);
      else localStorage.setItem(key, saved);
      previous = saved;
      history = value;
      failure = "";
      return true;
    } catch {
      failure =
        "Could not save your receipt history. Check available browser storage.";
      return false;
    }
  }
  function saveBudget() {
    const amount = budget.trim() ? receiptAmount(budget) : 0;
    if (amount == null || amount < 0) {
      failure = "Enter a monthly budget in kr. or clear the field.";
      return;
    }
    if (persist({ ...history, budget: amount })) {
      budget = amount ? kr(amount) : "";
      hint = "Budget saved";
    }
  }
  function open(index = -1) {
    text = "";
    hint = "";
    failure = "";
    editing = index;
    draft =
      index < 0 ? emptyDraft(today) : editReceipt(history.receipts[index]);
  }
  function cancel() {
    controller?.abort();
    draft = null;
    text = "";
    busy = false;
    hint = "";
    failure = "";
  }
  function read(source) {
    const candidate = parseReceipt(source, today);
    if (candidate.lines.length > 200 || source.length > 60000) {
      failure = "This receipt is too long. Use up to 200 lines.";
      return;
    }
    draft = candidate;
    failure = "";
    text = "";
    hint =
      "Check the store, date, lines and total. Remove personal details before saving.";
  }
  async function loadFile(event) {
    const input = event.currentTarget;
    const file = input.files?.[0];
    input.value = "";
    if (!file || busy) return;
    const task = new AbortController();
    controller = task;
    busy = true;
    progress = 0;
    failure = "";
    hint = "";
    try {
      let raw;
      if (/\.(txt|csv)$/i.test(file.name) || file.type.startsWith("text/")) {
        if (file.size > 250000) throw new Error();
        raw = await file.text();
      } else
        raw = await readReceipt(
          file,
          task.signal,
          (value) => (progress = value),
        );
      if (task.signal.aborted) return;
      if (!raw?.trim()) throw new Error();
      read(raw);
    } catch {
      if (!task.signal.aborted)
        failure =
          "Could not read the file. Try a clear photo, paste the text or enter the lines below.";
    } finally {
      if (!task.signal.aborted) busy = false;
    }
  }
  function save() {
    if (!entry || busy || entry.day > today) return;
    const receipts = [...history.receipts];
    if (
      duplicate(receipts, entry, editing) &&
      !confirm(
        t(
          "A receipt with this store, date and total already exists. Save another?",
        ),
      )
    )
      return;
    if (editing >= 0) receipts[editing] = entry;
    else receipts.push(entry);
    if (!persist({ ...history, receipts })) return;
    month = entry.day.slice(0, 7);
    cancel();
    hint = "Receipt saved on this device";
  }
  function remove(i) {
    if (
      confirm(t("Delete this receipt from this device?")) &&
      persist({
        ...history,
        receipts: history.receipts.filter((_, key) => key !== i),
      })
    )
      hint = "Receipt deleted";
  }
  function removeLine(i) {
    draft.lines = draft.lines.filter((_, pos) => pos !== i);
    if (!draft.lines.length) draft.lines.push(emptyLine());
  }
</script>

<details class="receipts">
  <summary><Receipt size={17} />{t("Receipts & spending")}</summary>
  {#if blocked}
    <p role="alert">
      {t("Receipt history is unavailable. Check this browser’s local storage.")}
    </p>
  {:else}
    <p>
      {t(
        "Receipts stay in this browser. Photos and pasted text are discarded after reading. Saved receipts are separate from shared baskets.",
      )}
    </p>
    {#if draft}
      {#if editing < 0}
        <label>
          {t("Receipt photo or text file")}
          <input
            type="file"
            accept="image/jpeg,image/png,image/webp,image/heic,image/heif,.csv,.txt"
            onchange={loadFile}
            disabled={busy}
          />
        </label>
        {#if busy}
          <p role="status">{t("Reading on this device…")} {progress}%</p>
        {:else}
          <details class="paste">
            <summary>{t("Paste receipt text")}</summary>
            <textarea
              aria-label={t("Receipt text")}
              placeholder={"Netto\nMælk  12,00\nPant A  1,00\nI alt  13,00"}
              bind:value={text}
              maxlength="60000"
              rows="5"
              spellcheck="false"
              autocomplete="off"></textarea>
            <button
              class="pill"
              disabled={!text.trim()}
              onclick={() => read(text)}
            >
              {t("Read lines")}
            </button>
          </details>
        {/if}
      {/if}
      {#if hint}<p role="status">{t(hint)}</p>{/if}
      <fieldset disabled={busy}>
        <legend>{t("Review receipt")}</legend>
        <div class="fields">
          <label>
            {t("Store")}<input
              type="text"
              bind:value={draft.store}
              maxlength="50"
              autocomplete="off"
            />
          </label>
          <label>
            {t("Purchase date")}<input
              type="date"
              max={today}
              min="2000-01-01"
              bind:value={draft.day}
            />
          </label>
        </div>
        <p>
          {t(
            "Enter each line total in kr. Use a minus sign for discounts and refunds.",
          )}
        </p>
        {#each draft.lines as line, i}
          <div class="receipt-line">
            <input
              aria-label={t("Line description") + " " + (i + 1)}
              maxlength="90"
              placeholder={t("Line description")}
              bind:value={line.name}
              autocomplete="off"
            />
            <select
              aria-label={t("Line type") + " " + (i + 1)}
              bind:value={line.kind}
            >
              {#each Object.entries(kinds) as [kind, name]}
                <option value={kind}>{t(name)}</option>
              {/each}
            </select>
            <input
              aria-label={t("Line total") + " " + (i + 1)}
              type="text"
              placeholder="0,00"
              inputmode={line.kind === "goods" ? "decimal" : "text"}
              bind:value={line.value}
              autocomplete="off"
            />
            <button
              class="pill"
              aria-label={t("Remove line") + " " + (i + 1)}
              onclick={() => removeLine(i)}
            >
              <Trash size={16} />
            </button>
          </div>
        {/each}
        <button
          class="pill"
          disabled={draft.lines.length >= 200}
          onclick={() => draft.lines.push(emptyLine())}
        >
          {t("Add line")}
        </button>
        <div class="fields review">
          <label>
            {t("Printed total (kr.)")}<input
              type="text"
              inputmode="decimal"
              bind:value={draft.paid}
              placeholder="0,00"
              autocomplete="off"
            />
          </label>
          <div>
            <small>{t("Sum of lines")}</small><strong>
              {money(review.paid)} kr.
            </strong>
          </div>
        </div>
        <p aria-live="polite">
          {t("Spending")}
          {money(review.spent)} kr. · {t("Deposit")}
          {money(review.pant)} kr.
        </p>
        {#if balance}
          <p class="warning" role="alert">
            {t("Difference from printed total")} · {money(balance)} kr.
          </p>
        {:else if !entry || draft.day > today}
          <p>
            {t(
              "Check the date, store, line descriptions and amounts. The sum must equal the printed total.",
            )}
          </p>
        {/if}
      </fieldset>
      <div class="actions">
        <button
          class="solid"
          disabled={!entry || draft.day > today || busy}
          onclick={save}
        >
          {t("Save receipt")}
        </button>
        <button class="pill" onclick={cancel}>{t("Cancel")}</button>
      </div>
    {:else}
      <div class="actions">
        <button class="solid" onclick={() => open()}>{t("Add receipt")}</button>
        <label>
          {t("Month")}<input
            type="month"
            bind:value={month}
            min="2000-01"
            max={today.slice(0, 7)}
          />
        </label>
      </div>
      {#if hint}<p role="status">{t(hint)}</p>{/if}
      <div class="report">
        <div class="pair">
          <b>{t("Spending before deposits")}</b><strong>
            {money(report.spent)} kr.
          </strong>
        </div>
        {#if history.budget}
          <progress
            aria-label={t("Monthly budget used")}
            max={history.budget}
            value={Math.max(0, report.spent)}
          ></progress>
          <div class="pair">
            <span>
              {t(report.spent > history.budget ? "Over budget" : "Budget left")}
            </span><b>{money(Math.abs(history.budget - report.spent))} kr.</b>
          </div>
        {/if}
        <div class="pair">
          <span>{t("Deposit")}</span><span>{money(report.pant)} kr.</span>
        </div>
        <div class="pair">
          <span>{t("Total paid")}</span><span>{money(report.paid)} kr.</span>
        </div>
      </div>
      <details class="budget">
        <summary>
          {t("Monthly budget")}{history.budget
            ? " · " + money(history.budget) + " kr."
            : ""}
        </summary>
        <div class="actions">
          <label>
            {t("Budget (kr.)")}<input
              type="text"
              inputmode="decimal"
              bind:value={budget}
            />
          </label>
          <button class="pill" onclick={saveBudget}>{t("Save budget")}</button>
        </div>
        <p>
          {t(
            "This budget applies to every month. Clear the field to remove it.",
          )}
        </p>
      </details>
      {#if report.rows.length}
        <h3>{t("Spending by store")}</h3>
        {#each report.stores as shop}<div class="pair">
            <span>{shop.name}</span><b>{money(shop.spent)} kr.</b>
          </div>{/each}
        <h3>{t("Receipts")}</h3>
        {#each report.rows as row}
          <details class="record">
            <summary>
              {displayDay(row.day)} · {row.store}<b>{money(row.paid)} kr.</b>
            </summary>
            {#each row.lines as line}
              <div class="pair">
                <span>
                  {line.name}<small>{t(kinds[line.kind])}</small>
                </span><span>{money(line.amount)} kr.</span>
              </div>
            {/each}
            <div class="actions">
              <button class="pill" onclick={() => open(row.i)}>
                {t("Edit receipt")}
              </button>
              <button class="pill" onclick={() => remove(row.i)}>
                {t("Delete receipt")}
              </button>
            </div>
          </details>
        {/each}
      {:else}
        <p>{t("No receipts saved for this month.")}</p>
      {/if}
    {/if}
    {#if failure}<p class="warning" role="alert">{t(failure)}</p>{/if}
  {/if}
</details>

<style>
  .receipts {
    margin: 12px 0;
    padding: 0 15px;
    border-radius: 16px;
    border: 1px solid var(--line);
    background: var(--surface);
    font-size: 14px;
    overflow-wrap: anywhere;
  }
  summary,
  .actions,
  .pair {
    display: flex;
    align-items: center;
    gap: 8px;
  }
  summary {
    cursor: pointer;
    padding: 14px 0;
    font-weight: 650;
  }
  .receipts > summary {
    font-size: 15px;
  }
  .paste,
  .budget,
  .record {
    border-top: 1px solid var(--line);
    margin: 10px 0;
  }
  .paste summary:before,
  .budget summary:before,
  .record summary:before {
    content: "▸";
  }
  details[open] > summary:before {
    transform: rotate(90deg);
  }
  .record summary b {
    margin-left: auto;
    white-space: nowrap;
  }
  .report {
    margin: 14px 0;
    background: var(--light);
    padding: 11px 14px;
    border-radius: 12px;
  }
  progress {
    accent-color: var(--green);
    width: 100%;
    margin-top: 5px;
  }
  .pair {
    justify-content: space-between;
    padding: 5px 0;
  }
  .pair > :last-child {
    white-space: nowrap;
  }
  .fields,
  .receipt-line {
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 7px;
    align-items: end;
  }
  .receipt-line {
    grid-template-columns: minmax(0, 2fr) minmax(0, 1fr) 100px auto;
    margin: 10px 0;
  }
  .review {
    margin-top: 14px;
    align-items: center;
  }
  .review strong,
  small {
    display: block;
  }
  .actions {
    align-items: flex-end;
    flex-wrap: wrap;
    margin: 12px 0;
  }
  .actions label {
    max-width: 100%;
  }
  input,
  select,
  textarea {
    min-width: 0;
    width: 100%;
    max-width: 100%;
    font: inherit;
    font-size: 16px;
    border: 1px solid var(--line);
    color: inherit;
    background: var(--surface);
    border-radius: 9px;
    padding: 8px;
  }
  label {
    display: grid;
    gap: 4px;
    min-width: 0;
    font-size: 13px;
    font-weight: 600;
  }
  input[type="file"] {
    font-size: 14px;
  }
  fieldset {
    border: 0;
    min-width: 0;
    padding: 0;
    margin: 12px 0;
  }
  legend,
  h3 {
    font-size: 15px;
    font-weight: 700;
    margin: 14px 0 8px;
    padding: 0;
  }
  p,
  small {
    color: var(--grey);
    line-height: 1.55;
  }
  .warning {
    color: var(--alert, #aa2233);
  }
  .receipt-line button {
    justify-self: end;
    min-height: 38px;
  }
  @media (max-width: 640px) {
    .receipt-line {
      grid-template-columns: minmax(0, 1fr) minmax(0, 0.8fr) auto;
      gap: 5px;
      padding: 8px 0;
      border-top: 1px solid var(--line);
    }
    .receipt-line input:first-child {
      grid-column: 1/-1;
    }
    .fields {
      grid-template-columns: 1fr;
    }
  }
</style>
