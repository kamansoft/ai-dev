# NestJS + TypeScript pack

Seen 2026-11-22 (see the standards index). Builds on the [TypeScript pack](typescript.md): apply both. Everything there (strategies instead of `switch`, collection methods instead of loops, `async` / `await`, modern syntax) applies to NestJS code; this pack adds only what NestJS changes. Tags: **[official]** (the NestJS documentation says so), **[default]**, **[convention]** (follows the Nest CLI's scaffolding or community practice), **[team]** (see the TypeScript pack).

## Read the repository first: which Nest major?

`@nestjs/core` in `package.json`. This pack was written for **Nest 12** (released 2026-08: ESM-only packages; running needs Node 20.19+ or 22.12+, the CLI generators need Node 22.22.3+, 24.15+ or 26+; Standard Schema validation; Vitest and oxlint as generated defaults). A repository on Nest 10 or 11 keeps its own conventions (CommonJS, Jest, ESLint, Joi `validationSchema`): follow it, and do not upgrade, swap the test runner or the linter as a side effect. Advice written for v11 about Joi `validationOptions` or `HealthIndicator` / `HealthCheckError` is outdated on v12.

Also check: the validation style (class DTOs with `class-validator`, or Standard Schema with Zod / Valibot / ArkType), whether `@nestjs/swagger` is installed (it changes where mapped types come from, rule 23), the logger (Nest `ConsoleLogger`, pino, ...), and the ORM or query layer (Prisma, TypeORM, Drizzle).

## How a request flows

Each concern has one place in the request pipeline; code in the wrong layer is the most common NestJS review finding.

```mermaid
sequenceDiagram
  participant Cl as Client
  participant MW as Middleware
  participant G as Guard
  participant I as Interceptor
  participant P as Pipe
  participant Ct as Controller
  participant S as Service
  participant St as Strategy / Repository
  Cl->>MW: HTTP request
  MW->>G: request context (request id, AsyncLocalStorage)
  G->>I: allowed? (authorization, rule 22)
  I->>P: before handler (timing, logging)
  P->>Ct: validated and transformed DTO (rules 4 to 9)
  Ct->>S: delegate (rule 3)
  S->>St: resolve strategy, call repository (rules 17, 18)
  St-->>S: result
  S-->>Ct: domain object or HttpException (rule 10)
  Ct-->>I: return value
  I-->>Cl: serialized response (rule 24), errors go through the exception filter
```

## Rules

### Structure and dependency injection

1. **[convention]** One feature per module folder: `x.module.ts`, `x.controller.ts`, `x.service.ts`, `dto/`, a `*.spec.ts` next to each class. Files `kebab-case`, classes `PascalCase` with the role as suffix (`OrdersController`, `OrdersService`, `CreateOrderDto`, `CardPaymentStrategy`).
2. **[official]** Providers are `@Injectable()` and registered in a module's `providers`. Cross-module use: the owner lists the provider in `exports` and the consumer lists the owner in `imports`. Constructor injection with `private readonly` parameters only; no `new Service()` in application code (isolated `new` is fine in a unit test).
3. **[convention]** Controllers stay thin: bind the route, the DTO and the pipes, then delegate to a service. No business logic, branching on business rules or data access in a controller.

### Validation at the boundary

4. **[official]** Every external input crosses a pipe at the boundary (pipes are the recommended place to validate at the system boundary).
5. **[official]** For class-DTO projects register `ValidationPipe` globally with `whitelist: true`, `forbidNonWhitelisted: true`, `transform: true` (each option is documented; the combination prevents mass assignment and turns payloads into DTO instances).
6. **[official]** DTOs are **classes**, not interfaces or type aliases: an interface arrives as `Object` metadata and is not validated.
7. **[official]** Every DTO property carries a `class-validator` decorator; without one `whitelist` strips it. Nested objects use `@ValidateNested()` plus `@Type()`. A discriminant that selects a strategy is validated against its allowed values (`@IsIn(PAYMENT_METHODS)` or `@IsEnum(...)`), so the registry lookup cannot miss.
8. **[official]** Path and query params use the built-in pipes: `@Param('id', ParseUUIDPipe) id: string`, `ParseIntPipe`, `ParseEnumPipe`, and so on.
9. **[official]** Nest 12 offers schema-first validation (`@Body({ schema })` with `StandardSchemaValidationPipe`, for Zod, Valibot or ArkType). Both pipes can be registered together (`ValidationPipe` only validates class-typed parameters, the schema pipe only parameters that declare a schema), but do not mix two validation styles on one parameter; follow the repository's choice.

### Errors, configuration, tests

10. **[official]** Throw `HttpException` subclasses (`NotFoundException`, `BadRequestException`, ...) from services; unknown errors become a 500 with `{ statusCode, message }`. Pass the original error as `{ cause }` (logged, never serialized) and, on v12, a stable `errorCode` (`new BadRequestException('Password is too weak', { errorCode: 'WEAK_PASSWORD' })`, serialized so clients branch on it instead of parsing messages). Cross-cutting error mapping (for example ORM "not found" to 404) goes in an `@Catch()` exception filter, not in try/catch blocks in controllers. Never return a stack trace to the client.
11. **[official]** Configuration through `@nestjs/config`: `ConfigModule.forRoot()` in the root module (`isGlobal: true`, `cache: true` are common), then inject `ConfigService`. Never read `process.env` in feature code. Group settings per feature with `registerAs('database', () => ({ ... }))` and inject the typed object with `@Inject(databaseConfig.KEY) private readonly db: ConfigType<typeof databaseConfig>`; use `getOrThrow()` for required values (its type excludes `undefined`). Validate the configuration at start-up (Nest 12: any Standard Schema, Zod recommended for new projects; Joi must be v18+ and its options move to `validationOptions.libraryOptions`).
12. **[official]** Unit tests use `Test.createTestingModule({ controllers, providers }).compile()` from `@nestjs/testing` and replace dependencies through the container (`overrideProvider`, `useValue`), not by monkey-patching. E2E tests use Supertest against `createNestApplication()`. Each strategy class gets its own unit test; the registry gets one test that every discriminant value resolves to a strategy.
13. **[convention]** E2E files in `test/` with the `.e2e-spec.ts` suffix. Runner: Vitest for an ESM project, Jest for CommonJS; do not mix Jest globals into a Vitest project. Under Nest 12 with ESM and Vitest, relative imports carry the `.js` extension (`./cats.service.js`).
14. **[official]** Keep `emitDecoratorMetadata` and `experimentalDecorators` enabled: the DTO and `ValidationPipe` flow and constructor injection by type need them.
15. **[official]** Logging through the Nest `Logger` (`private readonly logger = new Logger(OrdersService.name)`) or the repository's logger, never `console.log`. On v12 pass context as structured params, not string interpolation: `this.logger.log('Order paid', { orderId, method })`. JSON output (`new ConsoleLogger({ json: true })`) is configured once at bootstrap. No secrets, tokens or full request bodies in logs.
16. **[official]** Circular module dependencies are a design smell: fix the dependency direction (extract the shared part into its own module) before reaching for `forwardRef`. Barrel files (`index.ts`) are a frequent cause: do not use them for module and provider classes, and never import a file's own folder through its barrel.
17. **[convention]** Database access behind a repository or provider class; transactions are opened where the use case is orchestrated (the service), not in controllers.

### Strategies and providers

18. **[team]** The TypeScript pack's "a strategy per case, never `switch`" (rules 15 to 18) maps onto NestJS providers:
    - each strategy is an `@Injectable()` class implementing one contract; the contract is an **abstract class** (it is both the type and a runtime DI token) or an interface plus a `Symbol` token;
    - the registry is a **factory provider** that receives every strategy through `inject` and returns a `Record<Discriminant, Strategy>`, so a missing strategy is a compile error;
    - the service injects the registry and delegates; it never branches on the discriminant.

    ```ts
    // payments/payment-strategy.ts
    export const PAYMENT_METHODS = ['card', 'transfer', 'cash'] as const;
    export type PaymentMethod = (typeof PAYMENT_METHODS)[number];
    export type PaymentStrategies = Readonly<
      Record<PaymentMethod, PaymentStrategy>
    >;
    export const PAYMENT_STRATEGIES = Symbol('PAYMENT_STRATEGIES');

    export abstract class PaymentStrategy {
      abstract pay(order: Order): Promise<Receipt>;
    }

    // payments/strategies/card-payment.strategy.ts
    @Injectable()
    export class CardPaymentStrategy implements PaymentStrategy {
      constructor(private readonly gateway: CardGateway) {}
      async pay(order: Order): Promise<Receipt> {
        return this.gateway.charge(order.total, order.cardToken);
      }
    }

    // payments/payments.module.ts
    @Module({
      providers: [
        CardPaymentStrategy,
        TransferPaymentStrategy,
        CashPaymentStrategy,
        {
          provide: PAYMENT_STRATEGIES,
          useFactory: (
            card: CardPaymentStrategy,
            transfer: TransferPaymentStrategy,
            cash: CashPaymentStrategy,
          ): PaymentStrategies => ({ card, transfer, cash }),
          inject: [
            CardPaymentStrategy,
            TransferPaymentStrategy,
            CashPaymentStrategy,
          ],
        },
        PaymentsService,
      ],
      exports: [PaymentsService],
    })
    export class PaymentsModule {}

    // payments/payments.service.ts
    @Injectable()
    export class PaymentsService {
      constructor(
        @Inject(PAYMENT_STRATEGIES) private readonly strategies: PaymentStrategies,
      ) {}

      pay(order: Order): Promise<Receipt> {
        return this.strategies[order.paymentMethod].pay(order);
      }
    }
    ```

    When strategies live in many modules (plugin style), tag them with a decorator from `DiscoveryService.createDecorator<PaymentMethod>()`, collect them in `onModuleInit` with `discoveryService.getProviders({ metadataKey: PaymentHandler.KEY })`, and **fail at start-up** if a discriminant value has no strategy (discovery loses the compile-time check). Do not resolve strategies per call with `ModuleRef.get()` (a service locator hides dependencies); `ModuleRef` is for scoped providers only (`resolve()`), and `get()` cannot return them.
19. **[official]** An implementation chosen once per environment or configuration (real vs fake gateway, S3 vs local storage) is a provider choice in the module: `useClass` or `useFactory` with `inject: [ConfigService, ...]` returning one implementation of the abstract class. It is never an `if` inside the service.
20. **[official]** Interfaces are erased at runtime and cannot be DI tokens. Use an abstract class as the token (plain constructor injection, no `@Inject`), or a `Symbol` exported from one shared file and injected with `@Inject(TOKEN)`. Do not add new string tokens: unrelated providers can collide on the same string.
21. **[official]** Keep providers singleton (the default and the recommended scope). `Scope.REQUEST` bubbles up to every class that injects it, skips lifecycle hooks and costs an instance per request; for per-request data (user, tenant, correlation id, transaction) use `AsyncLocalStorage` (or `nestjs-cls` if the repository uses it) set in middleware. Singletons hold no per-request mutable state.

### Cross-cutting concerns in their layer

22. **[official]** Put each concern in its enhancer: authentication in middleware or a guard; **authorization in guards** with metadata from `Reflector.createDecorator<Role[]>()`; timing, logging, caching and response mapping in **interceptors** (they work on the RxJS `Observable` from `next.handle()`: use operators such as `map`, `tap`, `timeout`, `catchError` there instead of converting to promises); error mapping in **exception filters**. Global enhancers that need dependencies are registered as `{ provide: APP_GUARD | APP_INTERCEPTOR | APP_FILTER | APP_PIPE, useClass: ... }` in a module, not created with `new` in `main.ts`.
23. **[official]** Derive DTO variants with mapped types instead of copying properties and decorators: `export class UpdateOrderDto extends PartialType(CreateOrderDto) {}`, `PickType`, `OmitType`, `IntersectionType`. Import them from `@nestjs/swagger` when the project uses Swagger (from `@nestjs/graphql` in GraphQL projects), otherwise from `@nestjs/mapped-types`.
24. **[official]** Never return ORM entities or database rows as they are. Shape responses with `ClassSerializerInterceptor` plus `@Exclude()` / `@Expose()` (return class instances, or set `@SerializeOptions({ type: OrderResponse })`), or on v12 with `StandardSchemaSerializerInterceptor` and `@SerializeOptions({ schema })`. Declare the handler's return type so TypeScript checks the shape.
25. **[official]** Declare static routes before parameterized ones in a controller (`@Get('me')` before `@Get(':id')`): Express matches in declaration order and `:id` silently shadows `me`. v12 can report this (`routeConflictPolicy`, opt-in in `NestFactory.create`).

### Lifecycle, async and health

26. **[official]** Open connections and start background work in `onModuleInit` / `onApplicationBootstrap`, release them in `onModuleDestroy` / `onApplicationShutdown`. Graceful shutdown on `SIGTERM` (containers) needs `app.enableShutdownHooks()` at bootstrap. Hooks do not run for request-scoped classes, and on v12 their order follows the module hierarchy: do not depend on the order between sibling providers.
27. **[convention]** Route handlers and service methods are `async` and return `Promise<T>` with an explicit type; independent repository or HTTP calls in a service run with `Promise.all` (TypeScript pack, rules 24 to 31). Outbound HTTP uses `fetch` with `AbortSignal.timeout` or the repository's client; interceptors and microservice handlers keep RxJS where Nest hands them an `Observable`.
28. **[official]** Health checks with `@nestjs/terminus`: **liveness** checks only the process (no database: a restart does not repair it), **readiness** checks the dependencies the app cannot work without. Custom indicators use `HealthIndicatorService` (v12), not `HealthIndicator` / `HealthCheckError`; use `FetchHealthIndicator`, not the deprecated `HttpHealthIndicator`.
29. **[official]** Do not bypass validation: no `@Body() body: any` or `Record<string, unknown>` parameters, no `@Req()` to read fields a DTO should declare. Use `@Req()` / `@Res()` only for platform needs; write `@Res({ passthrough: true })` so interceptors and filters keep working.
30. **[convention]** Never `import type` a class that Nest reads through decorator metadata: injected constructor parameter types and DTO parameter types must be value imports, or the emitted metadata becomes `Object` and injection or validation breaks. `import type` is right for interfaces and type aliases (`import type { PaymentMethod } from './payment-strategy.js'`). Check this whenever the repository enables `consistent-type-imports` or `verbatimModuleSyntax`.
31. **[convention]** Do not edit `main.ts` beyond what the story needs: global pipes, enhancers, shutdown hooks and logger configuration are bootstrap wiring; feature code lives in modules.

## Deviations reviewers flag

DTO declared as an `interface`; validation without `whitelist` (mass assignment); `process.env.X` inside a service; business logic or repository calls in a controller; `new Service()` outside a test; swallowed errors or raw 500s with a stack trace; `forwardRef` as the first resort; Jest globals in a Vitest project; v11-era advice applied to a v12 project (or the other way round); changing the test runner or the linter inside a feature change. **Also:** a `switch` or `if` chain on a type, status or provider inside a service instead of strategy providers; a strategy registry that is not exhaustive (or a discovery registry without a start-up check); `ModuleRef.get()` used as a service locator; a string DI token in new code; `Scope.REQUEST` where `AsyncLocalStorage` would do; per-request state stored on a singleton; authorization inside a controller or service instead of a guard; an entity returned without serialization; an update DTO that copies the create DTO by hand; `@Get(':id')` declared before a static sibling route; a barrel import between providers; `import type` of an injected class or DTO; `console.log` or interpolated log messages instead of structured params; a liveness check that pings the database.

**ub-mode (changed code only, skill `aidev-ub-mode`):** a test that never failed first, or that would still pass if the function returned nothing; assertions only on mocks; outside data validated again deep inside a service instead of at the boundary; a silenced type checker; a `catch` / `except` that only hides an error; a changed function over CRAP 10, with a duplicate ≥ 0.8, or with a surviving or uncovered mutant and no logged reason (`ub.sh gate`, skill `aidev-quality-gates`); an edit outside the plan's file list.

## Enforcement (run in the container)

```bash
tsc --noEmit -p tsconfig.json
eslint .                      # or oxlint, if the repository uses the v12 default
prettier --check .
jest                          # or: vitest run     (e2e: the repository's test:e2e script)
```

Config files: `nest-cli.json`, `tsconfig.json` + `tsconfig.build.json`, `eslint.config.mjs`, `.prettierrc` (overrides only), `jest.config.*` or `vitest.config.*`. Use the repository's own `package.json` scripts when they exist. The optional `no-restricted-syntax` block of the TypeScript pack (bans on `switch` and index loops) works unchanged in a NestJS ESLint config.
