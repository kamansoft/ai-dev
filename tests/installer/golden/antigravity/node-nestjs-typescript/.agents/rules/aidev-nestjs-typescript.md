---
trigger: "glob"
globs:
  - "**/*.ts"
---
# TypeScript and NestJS: the rules most often broken

Full pack: skill `aidev-coding-standards` (`references/typescript.md`, and `references/nestjs-typescript.md` for NestJS). The standard decides HOW code is written, the repository decides WHERE files go; in doubt follow the repository, and the versions installed in the repository beat the pack.

- `strict` stays on. No `any`, no `as unknown as X`, no `@ts-ignore`; use `unknown` and narrow. `catch (e)` is `unknown`.
- Tooling stays on `typescript@^6` until typescript-eslint supports 7; do not upgrade majors inside a feature change.
- Naming: `PascalCase` types and classes, `camelCase` variables and functions, `UPPER_SNAKE_CASE` constants, `kebab-case.ts` files, no `I` prefix.
- Exported functions have explicit return types. No unhandled promises. No empty `catch`.
- No `switch`, and no `if` / `else if` chain on one discriminant (type, kind, status, provider): one strategy class per case behind a shared interface, resolved from a `Record<Discriminant, Strategy>` registry (NestJS: injectable strategies plus a factory provider). Pure value mappings are `as const` lookup objects.
- No index `for`, `while` or `for ... in` over collections: `map`, `filter`, `find`, `some`, `reduce`, `flatMap`, `Object.groupBy`, `Object.fromEntries`, `toSorted`, iterator helpers. `for ... of` only with a one-line reason (sequential `await`, generator, measured hot path).
- Async: `async` / `await` over Promises, no callbacks or `.then()` chains; independent calls with `Promise.all`; never `forEach(async ...)`; timeouts with `AbortSignal.timeout`; rethrow with `{ cause }`.
- Modern syntax only where the project's Node version and `tsconfig` `lib` allow it: `const`, `??`, `?.`, `readonly`, non-mutating array methods, `node:` imports.
- Configuration is read in one typed place (NestJS: `ConfigService`), never `process.env.X` in feature code.
- NestJS: DTOs are classes with `class-validator` decorators; `ValidationPipe` with `whitelist`, `forbidNonWhitelisted`, `transform`; thin controllers; constructor injection only; `HttpException` subclasses or an `@Catch()` filter for errors; tests with `Test.createTestingModule`.
- NestJS: singleton providers (per-request data through `AsyncLocalStorage`, not `Scope.REQUEST`); authorization in guards; responses serialized, never raw entities; no `import type` for injected classes or DTOs; abstract-class or `Symbol` DI tokens, not strings.
- Run in the container: `tsc --noEmit`, the repository's linter, `prettier --check`, the repository's test runner.
