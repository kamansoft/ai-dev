---
applyTo: "**/*.php"
---
# PHP: the rules most often broken

Full pack: skill `aidev-coding-standards` (`references/php.md`). The standard decides HOW code is written, the repository decides WHERE files go (and a framework's own conventions win over the pack); in doubt follow the repository, and the PHP floor and tools it declares in `composer.json` beat the pack.

- `declare(strict_types=1);` in every file, after the file docblock and before `namespace`. PER Coding Style (it replaces PSR-12): 4 spaces, LF, no closing `?>`, soft line limit 120, visibility on everything, no underscore prefix for private members.
- PSR-1 names (`StudlyCaps` classes, `camelCase` methods, `UPPER_SNAKE_CASE` constants) and PSR-4 autoloading: the namespace matches the folders and the class name matches the file name, declared in `composer.json`.
- Type everything. `?int $x = null`, never the implicit nullable `int $x = null`. PHPDoc only where the types cannot say it; never repeat a native type.
- No `die`/`exit`, no `@` suppression, no static or global state; constructor injection.
- PHPUnit: attributes (`#[Test]`, `#[DataProvider]`) on current majors, static data providers; do not bump the PHPUnit or PHP version in a feature change.
- Run in the container: `vendor/bin/php-cs-fixer fix --dry-run --diff`, `vendor/bin/phpstan analyse`, `vendor/bin/phpunit`, `composer validate --strict`.
