# TypeScript pack

Seen 2026-11-22 (see the standards index). Applies to every `.ts` file; NestJS projects add the NestJS pack. Tags: **[official]**, **[default]**, **[convention]**, **[team]** (a rule this toolkit's team adopted on purpose: it applies to all new code even where older code in the repository does otherwise, and loses only to the project's `docs/standards/` or a recorded story decision; see the skill's precedence chart).

## Read the repository first

`package.json` (TypeScript, typescript-eslint, Prettier, test runner and their majors), `tsconfig*.json`, the ESLint config, `.prettierrc`. Follow what the repository already uses. TypeScript 7 does not ship a compiler API yet, so **tooling stays on `typescript@^6`** (typescript-eslint supports `<6.1.0`); never move a project to 7 as a side effect.

**Which modern features can you use?** Two settings decide it: the Node.js version the code runs on (`engines` in `package.json`, `.nvmrc`, the `FROM node:` line of the Dockerfile) and the `target`/`lib` in `tsconfig.json` (TypeScript only knows a built-in if `lib` declares it). Use a feature only when both allow it; never raise `target`, `lib` or the Node version inside a feature change.

| Feature | Use it instead of | Node.js | TypeScript `lib` |
| --- | --- | --- | --- |
| `Object.hasOwn`, `Array#at(-1)`, `Error` `{ cause }` | `hasOwnProperty.call`, `arr[arr.length - 1]`, losing the original error | 16.9 | `es2022` |
| `structuredClone(value)` | `JSON.parse(JSON.stringify(value))` | 17 | `dom` or `@types/node` |
| `AbortSignal.timeout(ms)` / `AbortSignal.any([...])` | `Promise.race` with a `setTimeout` | 17.3 / 20.3 | `@types/node` |
| `findLast`, `findLastIndex` | reversing a copy, then `find` | 18 | `es2023` |
| `toSorted`, `toReversed`, `toSpliced`, `with` | `sort()`, `reverse()`, `splice()` that mutate the array | 20 | `es2023` |
| `Object.groupBy`, `Map.groupBy` | a `reduce` that builds groups | 21 | `es2024` |
| `Promise.withResolvers()` | `let resolve; new Promise((r) => (resolve = r))` | 22 | `es2024` |
| Iterator helpers: `map.values().filter(...).map(...).toArray()`, `Iterator.from(...)` | `[...map.values()]` followed by array methods, or a loop | 22 | `es2025` |
| `Set` methods: `union`, `intersection`, `difference`, `symmetricDifference`, `isSubsetOf` | hand-written loops over two sets | 22 | `es2025` |
| `Array.fromAsync(asyncIterable)` | a `for await` loop that pushes into an array | 22 | `esnext` |
| `Promise.try(fn)` | `new Promise((r) => r(fn()))` | 23 (24 LTS) | `es2025` |
| `RegExp.escape(text)` | a hand-written escaping regex | 24 | `es2025` |
| `using` / `await using`, `DisposableStack` | `try { ... } finally { close() }` | 24 | `esnext` |
| `Map#getOrInsert`, `getOrInsertComputed`, `Temporal` | `has` + `set` + `get`; `Date` arithmetic | 26 | `esnext` |

## Rules

### Types and tooling

1. **[official]** `"strict": true` in `tsconfig`. It is the default from TypeScript 6.0, so do not turn it off and do not add per-flag opt-outs.
2. **[official]** No `any`, `as unknown as X`, `// @ts-ignore`. Use `unknown` and narrow. `// @ts-expect-error` only with a reason, next to a test that proves it is still needed.
3. **[official]** `catch (e)` is `unknown` under `strict`: narrow before using it.
4. **[convention]** Optional hardening when the repository enables it: `noUncheckedIndexedAccess`, `noImplicitOverride`, `noImplicitReturns`, `noFallthroughCasesInSwitch`, `exactOptionalPropertyTypes`. They are not part of `strict`; do not add them to an existing project in a feature change.
5. **[official]** TypeScript 6 migration items: set `"types": ["node"]` (or the list the project needs) and `"rootDir": "./src"` explicitly; `moduleResolution: node10` is deprecated, use `nodenext` or `bundler`. TypeScript 6 adds `es2025` for `target` and `lib` (Iterator helpers, `Set` methods, `Promise.try`, `RegExp.escape` moved there from `esnext`).
6. **[convention]** Name types and classes `PascalCase`, variables, functions and properties `camelCase`, constants `UPPER_SNAKE_CASE`, files `kebab-case.ts`. No `I` prefix on interfaces.
7. **[convention]** Prefer `interface` for object shapes that are extended and `type` for unions and aliases; be consistent with the repository.
8. **[convention]** Explicit return types on exported functions; infer for local helpers. Exported API is typed, never `any`.
9. **[convention]** `async` functions return `Promise<T>`; never leave a promise unhandled (`@typescript-eslint/no-floating-promises`). No `async` without an `await` reason. The full async rules are 24 to 31.
10. **[convention]** Errors: throw `Error` subclasses with a message that names the failing input; do not throw strings; do not swallow errors in an empty `catch`.
11. **[convention]** One export concern per file; barrel files (`index.ts`) only where the repository already uses them.
12. **[default]** ESLint with typescript-eslint `recommended-type-checked` plus `stylistic-type-checked` (flat config `eslint.config.mjs`, `parserOptions` for typed linting); `strict-type-checked` only if the team opted in (its rules are not semver-stable).
13. **[default]** Prettier with its defaults (print width 80, 2 spaces, semicolons, double quotes, trailing commas `all`, LF). A `.prettierrc` only for deliberate deviations (for example `singleQuote: true`); do not fight the formatter by hand.
14. **[convention]** Tests live next to the code (`*.spec.ts` or `*.test.ts`, whichever the repository uses); one behavior per test; no logic in tests; mock at the boundary, not inside the unit.

### Branching: a strategy per case, never `switch`

Choosing behavior by a **discriminant** (a value that says which kind of thing you hold: a type, kind, status, provider, channel, role, event name) is the job of the **Strategy pattern**: one class per case, all implementing one interface, looked up in a typed registry. The "Replace Conditional with Polymorphism" refactoring describes the same move. Adding a case then means adding a class and one registry entry, not editing a growing `switch` that every case shares.

```mermaid
flowchart LR
  C[Caller] -->|"order.paymentMethod"| R["Registry: one strategy<br/>per PaymentMethod"]
  R --> A[CardPayment]
  R --> B[TransferPayment]
  R --> D[CashPayment]
  A & B & D -.implements.-> I["interface PaymentStrategy<br/>pay(order)"]
```

15. **[team]** No `switch` statements in new code, and no `if` / `else if` chains (two or more `else if`) that compare the same discriminant. Each case becomes a **strategy class** with its own code, implementing a shared interface; the caller resolves the strategy from a registry and calls it. Existing `switch` code is refactored only when the story changes that logic (scope rule).

    ```ts
    type PaymentMethod = "card" | "transfer" | "cash";

    interface PaymentStrategy {
      pay(order: Order): Promise<Receipt>;
    }

    class CardPayment implements PaymentStrategy {
      constructor(private readonly gateway: CardGateway) {}
      async pay(order: Order): Promise<Receipt> {
        return this.gateway.charge(order.total, order.cardToken);
      }
    }
    // TransferPayment and CashPayment follow the same shape.

    // Record<PaymentMethod, ...> fails to compile when a method has no strategy.
    const paymentStrategies: Readonly<Record<PaymentMethod, PaymentStrategy>> = {
      card: new CardPayment(cardGateway),
      transfer: new TransferPayment(bank),
      cash: new CashPayment(),
    };

    export function payOrder(order: Order): Promise<Receipt> {
      return paymentStrategies[order.paymentMethod].pay(order);
    }
    ```

16. **[team]** The registry is typed as `Record<Discriminant, Strategy>` (or built with `satisfies Record<Discriminant, Strategy>`) so a new member of the union without a strategy is a compile error. When the key comes from outside the type system (a request, a database row, a message), validate it first with a type guard (`Object.hasOwn(registry, key)`) and throw a named error (`UnsupportedPaymentMethodError`) for an unknown key; never fall through silently.
17. **[team]** A **pure value mapping** (kind to label, status to HTTP code, unit to factor) has no behavior to encapsulate: write it as a constant lookup object, not a strategy class and not a `switch`: `const STATUS_LABEL = { draft: "Draft", paid: "Paid" } as const satisfies Record<OrderStatus, string>;`.
18. **[team]** `if` stays for **guard clauses** (validate and return or throw early) and single yes/no decisions. No nested ternaries; no `else` after a `return` or `throw`. Frameworks with DI (NestJS) register strategies as providers: see the NestJS pack, rule 18.

### Iteration: collection methods, not loops

19. **[team]** Process collections with the built-in array and iterator methods, not with index loops. No `for (let i = 0; ...)`, `while` or `do ... while` over a collection, and never `for ... in` (it walks inherited keys; use `Object.keys`, `Object.values` or `Object.entries`). Pick the method that names the intent:

    | Intent | Method |
    | --- | --- |
    | transform every item | `map` |
    | keep some items | `filter` (several conditions in one `filter`, before `map`) |
    | transform and drop in one pass | `flatMap` (return `[]` to drop an item) |
    | first or last match / its index | `find`, `findLast`, `findIndex`, `findLastIndex` (not `filter(...)[0]`) |
    | is there any / do all match | `some`, `every` |
    | membership | `includes`, or `Set#has` for repeated lookups |
    | fold to one value (sum, max, total) | `reduce`, with an explicit initial value |
    | group by a key | `Object.groupBy`, `Map.groupBy` (not a hand-written `reduce`) |
    | build an object from a list | `Object.fromEntries(items.map((item) => [item.id, item]))` |
    | transform an object | `Object.fromEntries(Object.entries(obj).map(...))` |
    | sorted or reversed copy | `toSorted`, `toReversed` (not `sort()` on shared data) |
    | unique values | `[...new Set(items)]`; set algebra with `union`, `intersection`, `difference` |
    | `n` generated items | `Array.from({ length: n }, (_, index) => ...)` |
    | `Map`, `Set`, generator | iterator helpers (`map.values().filter(...).map(...).toArray()`), or `Array.from(iterable, mapFn)` when the `lib` lacks them |
    | side effect per item, synchronous | `forEach` (never with an `async` callback: see rule 27) |

    ```ts
    // Before
    const totals: number[] = [];
    for (let i = 0; i < orders.length; i++) {
      if (orders[i].status === "paid") totals.push(orders[i].total);
    }
    // After
    const totals = orders
      .filter((order) => order.status === "paid")
      .map((order) => order.total);
    ```

20. **[team]** `for ... of` is allowed only when a method cannot express the intent clearly, and the reason is written in a one-line comment: sequential `await` on purpose (rule 27), `yield` inside a generator, or a hot path where a benchmark showed the intermediate arrays matter.
21. **[team]** Callbacks stay small and pure: no mutation of outer variables inside `map`, `filter` or `reduce`, no index arithmetic. If a callback grows beyond a few lines, extract a named function (`orders.filter(isOverdue)`).
22. **[team]** `reduce` only for folding to a single value. When a `reduce` rebuilds what `filter` + `map`, `groupBy` or `Object.fromEntries` already do, use those instead.
23. **[convention]** Prefer native methods over utility libraries (`lodash` `map`, `groupBy`, `uniq`, `cloneDeep`): the native ones exist now (`Object.groupBy`, `Set`, `structuredClone`). Do not add such a dependency for something the language does.

### Async: Promises and `async` / `await`

24. **[convention]** Write asynchronous code with `async` / `await` over Promises. No callback-style APIs and no `.then()` chains in new code (`.then` / `.catch` only where an expression is required, for example a fire-and-forget handler). Use the Promise versions of Node APIs: `node:fs/promises`, `node:timers/promises` (`await setTimeout(ms)`), `node:stream/promises` (`pipeline`), `events.once`; `util.promisify` only for a legacy callback API that has no Promise version.
25. **[convention]** Run independent work concurrently: `const [customer, items] = await Promise.all([findCustomer(id), findItems(id)]);`. Use `Promise.allSettled` when one failure must not cancel the others (then inspect every result), `Promise.any` for the first success. Sequential `await` of independent calls is a performance bug.
26. **[convention]** Bound concurrency for large or unknown-size lists (process them in chunks with `Promise.all` per chunk, or the limiter the repository already uses) instead of starting thousands of requests at once.
27. **[default]** No `async` callback where the caller ignores the returned promise: `array.forEach(async ...)`, event handlers, `setTimeout(async ...)` (`@typescript-eslint/no-misused-promises`). Use `await Promise.all(items.map(async (item) => ...))` for concurrent work, or a `for ... of` with `await` and a comment when order matters (`// sequential: the provider rejects parallel writes`).
28. **[default]** Every promise is awaited, returned, or explicitly handled (`no-floating-promises`). A deliberate fire-and-forget is written `void task().catch((error: unknown) => logger.error(...))`, with a comment saying why nobody waits.
29. **[default]** Reject and throw only `Error` objects (`prefer-promise-reject-errors`, `only-throw-error`). When you catch to add context, rethrow with the cause: ``throw new OrderSyncError(`order ${id}`, { cause: error })``. Inside a `try` block, `return await` the promise so the `catch` sees its rejection and the stack trace keeps this frame.
30. **[convention]** Do not wrap a Promise-returning API in `new Promise(...)` (the "explicit construction" anti-pattern). Build a promise by hand only to adapt a callback or event API, and then prefer `Promise.withResolvers()` (Node 22+).
31. **[convention]** Timeouts and cancellation go through `AbortSignal`: `fetch(url, { signal: AbortSignal.timeout(5_000) })`, combined with `AbortSignal.any([...])`; not `Promise.race` with a `setTimeout` that is never cleared. Read async iterables (streams, paginated clients) with `for await ... of` or `Array.fromAsync`. Release resources in `finally`, or with `await using` where Node 24+ and the `esnext` lib allow it. Never block the event loop in a request path: no `readFileSync`, `execSync`, synchronous crypto or long CPU loops there.

### Modern, readable code

32. **[convention]** `const` by default, `let` only when the variable is reassigned, never `var`.
33. **[convention]** Do not mutate inputs or shared data: mark properties and parameters `readonly` (`readonly Item[]`, `Readonly<T>`); copy with spread (`{ ...order, status: "paid" }`, `[...items, item]`) or the non-mutating array methods (`toSorted`, `with`); deep-copy with `structuredClone`.
34. **[convention]** `??` and `??=` for defaults, not `||` (which also replaces `0`, `""` and `false`); optional chaining `a?.b?.()` instead of `a && a.b && a.b()` (`prefer-nullish-coalescing`, `prefer-optional-chain`). No non-null assertion `!` to silence the compiler: narrow instead.
35. **[convention]** Destructure what you use (`const { id, total } = order`); a function with more than three parameters takes one typed options object.
36. **[convention]** Template literals for string building; `at(-1)` for the last element; `Object.hasOwn` instead of `hasOwnProperty`; numeric separators for large literals (`5_000`).
37. **[convention]** Arrow functions for callbacks and short helpers; named `function` declarations or class methods for exported, reusable logic.
38. **[convention]** Model variants with **discriminated unions** (`{ kind: "card"; cardToken: string } | { kind: "cash" }`) and make illegal states unrepresentable; use `satisfies` to check a literal against a type while keeping its narrow inferred type.
39. **[convention]** For a fixed set of values in new code, prefer a string-literal union or an `as const` object plus its derived type (`type OrderStatus = (typeof ORDER_STATUS)[keyof typeof ORDER_STATUS]`) over `enum`; keep `enum` where the repository or a framework API already relies on it.
40. **[convention]** Import Node built-ins with the `node:` prefix (`import { readFile } from "node:fs/promises"`). Type-only imports use `import type` where the repository enables `consistent-type-imports` or `verbatimModuleSyntax` (NestJS exception: NestJS pack, rule 30).
41. **[convention]** Small functions that do one thing, named for what they return or do (`calculateTotal`, `isOverdue`); early returns keep nesting to two levels at most.

## Deviations reviewers flag

`any` or a cast chain; `@ts-ignore`; unhandled promises; `process.env.X` read all over the code instead of one typed config module; an exported function without a return type; a formatting change mixed into a logic change; a new dependency without a reason in the log. **Modern-code deviations:** a `switch`, or an `if` / `else if` chain on one discriminant, in new code (rules 15 to 18); a strategy registry that is not exhaustive or ignores unknown keys; an index `for`, `while` or `for ... in` over a collection; a `for ... of` without its reason comment; `filter(...)[0]`; `sort()` or `reverse()` on data the function does not own; a `reduce` that re-implements `groupBy` or `filter` + `map`; `forEach(async ...)`; sequential `await` of independent calls; `.then()` chains or callbacks in new code; `new Promise` around a Promise API; `Promise.race` timeouts; `||` used for defaults; a lodash call for something the language does; a feature newer than the project's Node version or `lib`.

**ub-mode (changed code only, skill `aidev-ub-mode`):** a test that never failed first, or that would still pass if the function returned nothing; assertions only on mocks; outside data validated again deep inside a service instead of at the boundary; a silenced type checker; a `catch` / `except` that only hides an error; a changed function over CRAP 10, with a duplicate ≥ 0.8, or with a surviving or uncovered mutant and no logged reason (`ub.sh gate`, skill `aidev-quality-gates`); an edit outside the plan's file list.

## Enforcement (run in the container)

```bash
tsc --noEmit -p tsconfig.json     # typecheck
eslint .                          # or the linter the repository uses (some repositories use oxlint)
prettier --check .
jest                              # or vitest run: whichever the repository uses
```

Minimal config files: `tsconfig.json` (`strict`, `types`, `rootDir`, `outDir`, `module`, `moduleResolution`, `target`/`lib` matching the Node version), `eslint.config.mjs`, `.prettierrc` (overrides only), the test runner config.

`recommended-type-checked` already enforces rules 27 to 29 (`no-floating-promises`, `no-misused-promises`, `await-thenable`, `require-await`, `only-throw-error`, `prefer-promise-reject-errors`, `no-for-in-array`); `stylistic-type-checked` adds `prefer-for-of`, `prefer-find`, `prefer-nullish-coalescing`, `prefer-optional-chain`. The **[team]** bans on `switch` and index loops are enforced by the review pass; a repository can make them lint errors with ESLint's core `no-restricted-syntax` rule. Adding it changes the linter config, so it is its own approved change, never part of a feature:

```js
// eslint.config.mjs, inside the config object for src/**/*.ts
rules: {
  "no-restricted-syntax": [
    "error",
    { selector: "SwitchStatement", message: "Use a strategy registry (TypeScript pack, rules 15-17)." },
    { selector: "ForStatement", message: "Use array or iterator methods (TypeScript pack, rule 19)." },
    { selector: "ForInStatement", message: "Use Object.keys/values/entries (TypeScript pack, rule 19)." },
    { selector: "WhileStatement", message: "Use array or iterator methods (TypeScript pack, rule 19)." },
    { selector: "DoWhileStatement", message: "Use array or iterator methods (TypeScript pack, rule 19)." },
  ],
},
```
