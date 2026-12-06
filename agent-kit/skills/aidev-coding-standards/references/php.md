# PHP pack

Seen 2026-11-19 (see the standards index). Tags: **[official]** (PHP-FIG or the PHP manual), **[default]** (a tool's setting), **[convention]**.

## Read the repository first

`composer.json` (`require.php`, `autoload`, dev dependencies), `composer.lock`, `phpstan.neon`, `.php-cs-fixer.dist.php`, `phpunit.xml(.dist)`, and the framework in use (Laravel, Symfony, none): framework conventions win over this pack where they differ, and the repository's PHP floor decides which language features you may use. For a new project: PHP 8.3 or newer, preferably 8.4 or 8.5 (8.2 is security-only until 2026-12-31; 8.6 was released 2026-11-19).

## Rules

1. **[official, PER Coding Style 3.1]** PER Coding Style replaces PSR-12 (php-fig.org still lists PSR-12 as accepted; do not cite it as the latest). File header order: `<?php`, file docblock, `declare(strict_types=1);`, `namespace`, class `use` imports, then `use function`, then `use const`, one blank line between blocks; imports never start with a backslash.
2. **[convention]** Every PHP file declares `declare(strict_types=1);`. PER-CS shows it in every example; making it mandatory is community practice.
3. **[official, PER-CS]** LF line endings, one LF at the end of the file, no closing `?>` tag, no trailing whitespace, 4 spaces, no tabs. No hard line limit; the soft limit is 120 characters and lines should stay under 80 where practical.
4. **[official, PER-CS]** Keywords and types in lower case; short forms `bool` and `int`.
5. **[official, PER-CS]** Visibility on every property, method and constant; no `var`; no underscore prefix for private or protected members; one property or constant per statement. `extends` and `implements` stay on the class-name line; the class opening brace goes on its own line.
6. **[official, PSR-1]** Class names `StudlyCaps`, methods `camelCase`, class constants `UPPER_SNAKE_CASE`. A file either declares symbols (classes, functions, constants) or causes side effects, never both.
7. **[official, PSR-4]** The namespace prefix maps to a base directory and the sub-namespace to sub-folders with matching case; the class name equals the file name plus `.php` (`App\Foo\Bar` is `src/Foo/Bar.php`). Declare it in `composer.json` under `autoload.psr-4` (tests under `autoload-dev`) and run `composer dump-autoload` after changing it.
8. **[convention]** Type everything: parameters, return types, properties. Write `?int $b = null`; the implicit nullable `int $b = null` is deprecated since PHP 8.4.
9. **[convention]** Prefer `readonly` properties or classes, enums, constructor property promotion and `match` (PHP 8.2+); keep within the repository's PHP floor.
10. **[default]** PHPStan runs at a level stated in `phpstan.neon` (0 to 10, cumulative; 6 reports missing type hints, 7 partly wrong unions, 8 nullable misuse, 9 strict about explicit `mixed`, 10 reports even implicit `mixed`). Set the project's current level and ratchet it up; use a baseline for legacy errors, never blanket ignores. Psalm is an alternative, not a companion.
11. **[convention]** PHPDoc only where the type system cannot say it (`list<Foo>`, `array<string, int>`, `@throws`); never repeat the native type. (PSR-5 and PSR-19 are still drafts: there is no accepted PHPDoc standard.)
12. **[default]** PHP-CS-Fixer with the `@PER-CS` rule set (the older `@PER` set is deprecated) and `declare_strict_types` (a risky rule: `setRiskyAllowed(true)`); or PHP_CodeSniffer when the repository already uses it. Do not run two formatters.
13. **[default]** PHPUnit: tests extend `PHPUnit\Framework\TestCase`; metadata as attributes (`#[Test]`, `#[DataProvider]`) rather than doc-comment annotations on current majors; data providers `public static`; set `failOnWarning` and `failOnRisky`. Choose the PHPUnit major from the repository's lowest PHP (13 needs PHP 8.4, 12 needs 8.3, 11 needs 8.2): do not bump it in a feature change.
14. **[convention]** No `die`/`exit`, no `@` error suppression, no static or global state in application code; inject dependencies through the constructor.
15. **[convention]** Throw specific exceptions with a message that names the bad value; do not catch `\Throwable` just to ignore it.

## Deviations reviewers flag

A missing `declare(strict_types=1)`; untyped parameters, properties or returns, or a bare `array` where the shape is known; a docblock that repeats a native type; underscore-prefixed private members; PSR-4 mismatches (wrong case in a file or namespace); tabs, CRLF or a closing `?>`; a PHPStan ignore without an identifier and a reason; implicit nullable parameters; tests that rely on annotations or non-static providers on a current PHPUnit; citing PSR-12 as the newest style standard.

## Enforcement (run in the container)

```bash
vendor/bin/php-cs-fixer fix --dry-run --diff     # format check (drop --dry-run to apply)
vendor/bin/phpstan analyse                       # reads phpstan.neon
vendor/bin/phpunit                               # reads phpunit.xml(.dist)
composer validate --strict
```

Config files: `composer.json`, `.php-cs-fixer.dist.php` (`@PER-CS`, `declare_strict_types`, `setRiskyAllowed(true)`), `phpstan.neon` (`level`, `paths: [src, tests]`, optional `baseline`), `phpunit.xml.dist` (`<source>`, `<testsuites>`).
