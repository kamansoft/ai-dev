import {
  BadRequestException,
  Injectable,
  type PipeTransform,
} from '@nestjs/common';

const ALIAS = /^[a-z0-9][a-z0-9-]{0,62}$/;

/** Accepts only a network alias (lower case letters, digits and dashes), so a path parameter can never become an arbitrary URL. */
@Injectable()
export class ParseAliasPipe implements PipeTransform<string, string> {
  transform(value: string): string {
    if (!ALIAS.test(value)) {
      throw new BadRequestException(
        'alias must be lower case letters, digits and dashes',
      );
    }
    return value;
  }
}
