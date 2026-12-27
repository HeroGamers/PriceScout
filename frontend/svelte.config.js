import adapter from "@sveltejs/adapter-static";
const stage = ".svelte-kit/staged";
export default { kit: { adapter: adapter({ pages: stage, assets: stage }) } };
