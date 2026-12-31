// Keep catalogue calculations usable outside Svelte. Rendering reads the
// current language, including when a shopper switches with a dialog open.
import { translate } from "./language.svelte.js";
import {
  amount as formatAmount,
  packLabel as formatPack,
  lineDetail as formatDetail,
  unit as formatUnit,
} from "./search.js";

export const amount = (item) => formatAmount(item, translate);
export const packLabel = (item, withBrand = false) =>
  formatPack(item, withBrand, translate);
export const unit = (item) => formatUnit(item, translate);
export const lineDetail = (item) => formatDetail(item, translate);
