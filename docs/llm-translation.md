# LLM translation layer (BYOK)

Natural language → `Program`. The LLM translates language into a
functional program and nothing else: it never places geometry, and the
deterministic solver still owns the plan. Implemented in `parti/llm.py`
(pure Python standard library, `urllib` transport).

## Usage

Bring your own key. Configuration is explicit arguments or environment
variables — Parti ships no key, no default model, and **no fallback**:
if anything is missing, it raises before any network call and says what
is missing. It never silently substitutes rule-based generation or a
mock.

```bash
export PARTI_LLM_BASE_URL="https://api.example.com/v1"   # OpenAI-compatible
export PARTI_LLM_MODEL="your-model-name"
export PARTI_LLM_API_KEY="..."                            # your key

python3 -m parti --describe "12x10 米用地,三居室,客厅朝南,带弧形落地窗"
```

```python
from parti import translate_description, to_building_plan, solve

program, capability_gaps = translate_description("a small cafe, ...")
document = to_building_plan(program, capability_gaps)  # gaps on the IR doc
plan = solve(program)                                  # degradations on plan
```

Explicit config instead of env: `LlmConfig(base_url=..., model=...,
api_key=...)`, passed as `translate_description(text, config=cfg)`.
Only `PARTI_LLM_*` variables are read — deliberately not generic
`OPENAI_*` ones — so a key meant for one provider is never picked up and
sent to a different configured endpoint. The key is sent only in the
`Authorization` header to `{base_url}/chat/completions` (if `base_url`
already ends in `/chat/completions` it is used as-is); it never appears
in the request body, logs, or error messages (error excerpts are
redacted). `base_url` must be http(s) with no embedded credentials or
query string.

The output-token cap is explicit (`max_tokens`, default 8192,
`PARTI_LLM_MAX_TOKENS` or `LlmConfig(max_output_tokens=...)` to
change it; malformed values are named config errors, never coerced).
Increment 234: the provider default cap cut a long valid program
mid-JSON (`finish_reason=length`, 21329 chars) and it surfaced as a
generic parse failure. Now a length cut raises a named
`output_truncated` transport error -- partial output is never parsed
and no retry is made -- and every LLM fallback (single building,
masterplan composition, bespoke building) writes its failure reason
verbatim into `decision.assumptions`, not only into degradations.
The cap is a ceiling, not spend; billing follows actual output.

The endpoint must speak the OpenAI chat-completions shape
(`choices[0].message.content`). No provider-specific structured-output
feature is relied on — portability across BYOK endpoints matters more,
and the strict parser below is the real gate. `temperature` is 0.

## The contract: prompt + JSON schema

`SYSTEM_PROMPT` and `PROGRAM_JSON_SCHEMA` in `parti/llm.py` are the
contract; the schema is embedded verbatim in the prompt. Shape:

```json
{
  "building_type": "house | cafe | small_office",
  "site": {"width_m": 12, "depth_m": 10, "entrance_edge": "south",
           "max_floors": 1, "floor_height_m": 3.0},
  "corridor_width_m": 1.2,
  "stair_core": {"anchor": "west"},
  "rooms": [
    {"id": "living", "use": "living", "target_area_m2": 28,
     "min_width_m": 3.6, "needs_daylight": true, "floor": 0,
     "adjacent_to": ["kitchen"]}
  ],
  "capability_gaps": [
    {"kind": "unsupported_feature", "source_text": "弧形落地窗",
     "detail": "IR 没有弧形墙/窗,已按普通采光处理"}
  ]
}
```

`use` is the closed `RoomUse` enum from the IR (living, bedroom,
kitchen, bathroom, study, dining, entry, corridor, cafe_seating,
counter, storage, office, meeting, wc, utility). A test pins the schema
enums to the IR enums so the two cannot drift apart silently.

## Capability gaps: the receipt for unexpressed intent

Every part of the request that cannot become program must come back as
a `capability_gaps` entry — structured, not prose:

| kind | meaning |
|---|---|
| `unsupported_feature` | IR/solver cannot express it (curved walls, roof form, style, materials, furniture, exact room dimensions, exact stair position beyond the east/west core strip, split levels, double-height voids, views beyond entrance/daylight, a room use or building type outside the enums — closest enum used, substitution stated) |
| `ambiguous` | request admits more than one reading; the chosen reading is stated |
| `missing_info` | user did not specify; the assumed value is stated |

Each entry quotes the user's words in `source_text` and explains in
`detail`. Parsed gaps are `CapabilityGap` objects; `to_building_plan`
puts them on `BuildingPlan.capability_gaps`, and the CLI prints them
before the plan, alongside (not merged into) solver degradations. An
empty gap list is the model's claim that everything was expressed.

Honesty limit: the parser can verify gap *shape*, not gap
*completeness*. A model that drops a requirement and reports no gap
cannot be caught by this layer; that is what evaluation and the user
reading the receipt are for. No translation-quality claim is made —
real-provider runs (2026-12-30/31, see Boundaries) evidence pipeline
and discipline only.

## Strict parsing: errors, not repairs

`parse_program_json(text) -> ProgramTranslation` (iterates as
`(Program, list[CapabilityGap])`, plus `gene_deepening_reports` --
the partial-gene self-report channel, increment 103, see
`docs/gene-deepening-self-report.md`) is a pure
function, separated from transport so it is fully testable offline. It
collects **every** violation and raises `ProgramParseError` with the
full list (`.errors`); nothing is guessed, defaulted-over, or repaired:

- invalid JSON, markdown fences, prose around the JSON, duplicate keys,
  `NaN`/`Infinity` → rejected (the prompt demands bare JSON);
- **unknown fields at any level → error, not a capability gap.**
  Decision: an invented field may carry intent that ignoring it would
  silently drop, and re-filing it as a gap would hide that the model
  broke the contract. Extra intent has a sanctioned channel —
  `capability_gaps` — and must use it;
- unknown `use` / `building_type` / `entrance_edge` / gap `kind` →
  error naming the allowed values;
- duplicate room ids, `adjacent_to` pointing at a nonexistent room or
  at itself, duplicate adjacency entries → error;
- missing required fields, wrong types (including `true` as an area),
  non-finite or non-positive areas/widths/site dimensions,
  `corridor_width_m < 0`, `max_floors < 1`, room `floor` not an
  integer `>= 0`, `stair_core` present without an `anchor` of
  `east`/`west` or with non-positive `width_m`/`depth_m` → error;
- the resulting `Program` must also pass the IR's own `validate()`
  (which names a room `floor >= site.max_floors`, cross-floor
  `adjacent_to` -- a shared wall cannot span storeys -- and a
  `stair_core` that leaves no room width or exceeds site depth).

Omitted *optional* fields (`min_width_m`, `needs_daylight`, `floor`
(omitted = ground storey 0; increment 224 -- before it the contract
had no room floor at all, so every model program put every room on
the ground storey whatever `max_floors` said, and vertical
organisation could only return as a capability gap),
`adjacent_to`, `corridor_width_m`, `stair_core` (omitted = no
explicit core; increment 225 -- before it the contract had no
stair-core field at all, so every multi-storey model program
triggered the solver's named default core and the model could
never decide which side strip the vertical core takes; present
requires `anchor`, with `width_m`/`depth_m` defaulting to the
2.4 x 5.4 m dog-leg footprint), `entrance_edge`, `max_floors`,
`floor_height_m`, `capability_gaps`, `gene_deepening_reports`) take
the documented IR defaults (absent reports claim nothing).
That is not a repair of invalid values — invalid values error — but it
is a default, so the prompt instructs the model to emit every field it
can determine and to record assumptions as `missing_info` gaps.

Transport failures speak too: HTTP errors raise `LlmTransportError`
with the status and a redacted body excerpt; unreachable endpoints and
malformed response shapes raise with what was expected vs. found.

## Boundaries (explicitly not done)

- No retry/repair loop: a contract-breaking response is reported, not
  sent back to the model for fixing. (A bounded, visible repair round
  is a later decision.)
- No streaming, no tool/function calling, no provider-specific
  structured-output modes, no key storage — the key lives in the
  caller's environment/config only.
- No sanity caps on room count or areas beyond positivity; an absurd
  program reaches the solver, whose degradations (e.g. `site_overflow`)
  report the consequences.
- Inherited IR limits still apply: rectangular layout per floor,
  no wall thickness, no door/window placement, no exact stair
  position beyond the east/west core strip / split levels /
  double-height voids. Requests beyond them are
  `unsupported_feature` gaps, per the prompt. Room-to-floor
  assignment is expressible since increment 224 and the stair-core
  side since increment 225; a multi-storey program that omits
  `stair_core` still gets the solver's default core, named as a
  degradation.
- Real-provider runs have happened (DeepSeek extended set settled
  2026-12-31: 16/16 consulted, silent_fallback 0, single run;
  Gemini second provider 2026-12-30, zero fallback) -- pipeline and
  discipline evidence only, not a design-quality conclusion. The
  room-`floor` (increment 224) and `stair_core` (increment 225)
  channels are fake-transport verified only; no real run has
  exercised them yet.
