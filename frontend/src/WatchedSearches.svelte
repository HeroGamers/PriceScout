<script>
  import { translate as t } from "./language.svelte.js";
  import { money, lineTitle } from "./search.js";
  import { amount } from "./display.js";
  import { ruleKey } from "./searchWatches.js";
  import SearchWatch from "./SearchWatch.svelte";
  import ChevronRight from "@lucide/svelte/icons/chevron-right";
  let { matches, retailers, onchange, onsearch, onopen, shortDate } = $props();
  const suffix = (unit) =>
    unit === "pack" ? t("pack") : unit === "piece" ? t("pcs.") : unit;
</script>

<section class="watches">
  <h3>{t("Saved searches")}</h3>
  <p>
    {t(
      "Checked on this device when you use PriceScout, using your selected stores and area. A listed price does not confirm stock.",
    )}
  </p>
  {#each matches as { rule, best, next, hit } (ruleKey(rule))}
    <div class={["watch", { hit }]}>
      <button class="query" onclick={() => onsearch(rule)}>
        {rule.q}<ChevronRight size={16} />
      </button>
      <small>
        {[
          rule.flavour,
          rule.sizeLabel,
          rule.fat ? t("Max.") + " " + rule.fat + " %" : "",
          rule.offers ? t("Offers only") : "",
          rule.member ? t("Member prices allowed") : "",
        ]
          .filter(Boolean)
          .join(" · ")}
      </small>
      <strong>
        {rule.target
          ? t("Max.") + " " + money(rule.target) + " kr./" + suffix(rule.unit)
          : t("All prices") + " · " + suffix(rule.unit)}
      </strong>
      {#if !best}<p>{t("No confirmed price now")}</p>{/if}
      {#each [best, next] as match}
        {#if match}
          <button class="match" onclick={() => onopen(match.item)}>
            <span>
              <small>
                {match.starts
                  ? t("From") + " " + shortDate(match.starts)
                  : t("Now")} · {retailers[match.row.store]}{match.row.member
                  ? t(" · Member")
                  : ""}
              </small>
              {lineTitle(match.row)}
              <small>{amount(match.row)} · {money(match.row.price)} kr.</small>
            </span>
            <b>{money(match.price)} kr./{suffix(rule.unit)}</b>
          </button>
        {/if}
      {/each}

      {#if hit}<small class="reached">
          ✓ {rule.target ? t("Target reached") : t("Listed in the catalogue")}
        </small>{:else if next}<small class="reached">
          {t("Upcoming match")}
        </small>{/if}
      <SearchWatch {rule} editing onchange={(value) => onchange(rule, value)} />
    </div>
  {/each}
</section>

<style>
  .watches {
    margin: 0 0 24px;
  }
  .watch {
    padding: 14px 16px 4px;
    margin: 10px 0;
    background: var(--surface);
    border: 1px solid var(--line);
    border-radius: 16px;
    overflow-wrap: anywhere;
  }
  .hit {
    border-color: var(--green);
  }
  p,
  small {
    display: block;
    color: var(--grey);
    font-size: 13px;
    line-height: 1.45;
    margin: 4px 0;
  }
  .query {
    font-size: 17px;
    font-weight: 720;
    color: var(--green);
    text-align: left;
  }
  .match {
    margin-top: 10px;
    padding: 8px 0;
    width: 100%;
    text-align: left;
    justify-content: space-between;
    border-top: 1px solid var(--line);
  }
  .match b {
    font-size: 14px;
    white-space: nowrap;
  }
  .reached {
    color: var(--green);
    font-weight: 650;
  }
  strong {
    font-size: 14px;
  }
</style>
