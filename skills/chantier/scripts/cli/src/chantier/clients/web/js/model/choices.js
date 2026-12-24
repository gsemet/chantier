// The Configuration page's choices, pure (no DOM): what a role's list holds, how a model reads
// (a `newest-<family>` choice or an exact one), and how a list changes. A list holds words as a
// file writes them (`sonnet`, `Claude Sonnet 5.6`): they are compared by what they mean, as the
// board read them (`host.words`), never by their text.
import { parseModel } from './models.js';
import { t } from './words.js';

const NEWEST = 'newest-';
const WEAKER = ['surface', 'defaults'];

export const flat = (value) => (value == null ? [] : [value].flat().map(String));

// What the planning surface's project file holds for a key; a held reset counts as nothing.
export const mine = (held) => {
  const own = held?.layers?.['surface project'];
  return own === 'reset' ? null : (own ?? null);
};

// The layer weaker than the project's file that gives a key: the surface's, else the shipped one.
export const weaker = (held) => {
  const layers = held?.layers ?? {};
  const layer = WEAKER.find((l) => layers[l] != null && layers[l] !== 'reset');
  return { layer: layer ?? null, value: layer ? layers[layer] : null };
};

// Where editing a list starts: the project file's own list, else the weaker layers' one.
export const listOf = (row, key) => {
  const own = mine(row[key]);
  return flat(own ?? weaker(row[key]).value);
};

// The list in effect, whichever layer gives it, each entry as written.
export const effectiveList = (row, key) => (row[key].list ?? []).map((m) => m.alias ?? m.id);

const base = (word) => String(word).split('/').pop();
export const isParent = (word) => base(word).toLowerCase() === 'inherit';
const capital = (text) => text.charAt(0).toUpperCase() + text.slice(1);

// A word the board did not read (a menu's family, catalogue or typed identifier) means itself.
const meaning = (host, word) => host.words?.[word] ?? { id: word };

// The family a word names as "newest": `newest-opus`, or what the board reads so (on Claude Code
// the bare `opus`).
function familyOf(host, word) {
  const name = base(meaning(host, word).alias ?? word).toLowerCase();
  if (!name.startsWith(NEWEST)) return null;
  const found = (host.families ?? []).find((f) => f.alias.toLowerCase() === name);
  return { name: name.slice(NEWEST.length), id: found?.id ?? null };
}

// An exact identifier as the CLI tells models apart: the provider kept, and where any identifier
// is taken (T3 Code) the `.` and `-` of a version read as one.
const told = (host, id) => {
  const low = String(id).toLowerCase();
  return host.open_models ? low.replace(/(?<=\d)-(?=\d)/g, '.') : low;
};

// The exact model a word stands for: what tells two entries of one list apart.
export const idOf = (host, word) => told(host, familyOf(host, word)?.id ?? meaning(host, word).id);

// The word two entries share when they are the same choice ("Newest Opus" and an exact Opus
// are two choices).
export const choiceOf = (host, word) => {
  const family = familyOf(host, word);
  return family ? `${NEWEST}${family.name}` : idOf(host, word);
};

// Whether a written word is the choice `wanted`. A bare family word is two: its family's newest,
// and the exact model a start reads for it (the one the page lists it as).
const isChoice = (host, word, wanted) => {
  if (choiceOf(host, word) === wanted) return true;
  const { id, alias } = meaning(host, word);
  return (
    Boolean(alias) && !base(word).toLowerCase().startsWith(NEWEST) && told(host, id) === wanted
  );
};

// "6.2 Sol" reads "Sol 6.2", "4.5" reads "Grok 4.5".
function versioned({ provider, name, version }) {
  if (provider === 'anthropic') return version;
  const parts = /^(\d+(?:\.\d+)?)(?:\s+(.*))?$/.exec(version);
  return parts?.[2] ? `${parts[2]} ${parts[1]}` : `${name} ${version}`;
}

function describeNewest(hostId, family) {
  const parsed = parseModel(family.id ?? '');
  const name = capital(family.name);
  const version = /\d+(?:\.\d+)?/.exec(parsed.version)?.[0] ?? null;
  return {
    provider: family.id ? parsed.provider : null,
    short: name,
    long: t('config.newest_model', { family: name }),
    now: hostId === 'claude' ? null : version,
    newest: true,
  };
}

// How a model reads: `short` on a card, `long` in a menu or a select, `now` the version a
// "newest" choice stands for today (none on Claude Code, which picks it).
export function describe(host, hostId, word) {
  if (isParent(word)) {
    const text = t('config.parent_model');
    return { provider: null, short: text, long: text, now: null, newest: false };
  }
  const family = familyOf(host, word);
  if (family) return describeNewest(hostId, family);
  const id = base(meaning(host, word).id);
  const parsed = parseModel(id);
  if (!parsed.provider) {
    return { provider: null, short: word, long: word, now: null, newest: false };
  }
  const long = versioned(parsed);
  // Claude Code starts a family's exact model as it starts its alias: the card reads the same
  const same =
    hostId === 'claude' &&
    (host.families ?? []).find((f) => f.id.toLowerCase() === id.toLowerCase());
  const short = same ? capital(same.alias.slice(NEWEST.length)) : long;
  return { provider: parsed.provider, short, long, now: null, newest: false };
}

// The list changes of the editor. `inherit` is alone in its list.
export const moveUp = (list, i) => {
  const out = [...list];
  [out[i - 1], out[i]] = [out[i], out[i - 1]];
  return out;
};
export const removeAt = (list, i) => list.filter((_, at) => at !== i);
export const putAt = (list, i, word) => {
  if (isParent(word)) return [word];
  const rest = list.length === 1 && isParent(list[0]) ? [] : list;
  const out = [...rest];
  out[Math.min(i, out.length)] = word;
  return out;
};

// "Everywhere, replace": the list with each entry of the choice `from` replaced by `to`, a model
// it would then name twice kept at its first place only; null when the list does not hold `from`.
export function replaced(host, list, from, to) {
  const wanted = choiceOf(host, from);
  if (!list.some((w) => isChoice(host, w, wanted))) return null;
  if (isParent(to)) return [to];
  const seen = new Set();
  const out = [];
  for (const word of list.map((w) => (isChoice(host, w, wanted) ? to : w))) {
    const id = idOf(host, word);
    if (!seen.has(id)) out.push(word);
    seen.add(id);
  }
  return out;
}
