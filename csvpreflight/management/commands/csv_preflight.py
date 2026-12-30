from django.apps import apps
from django.core.management.base import BaseCommand, CommandError

from csvpreflight.cli import add_arguments, check
from csvpreflight.model_rules import rules_from_model


def get_model(label):
    try:
        return apps.get_model(label)
    except (LookupError, ValueError) as exc:
        raise CommandError(f"Unknown model: {label}. Use app_label.ModelName.", returncode=2) from exc


def get_rules(label, skip):
    if not label:
        if skip:
            raise CommandError("--skip needs --model.", returncode=2)
        return {}
    model = get_model(label)
    try:
        return rules_from_model(model, skip)
    except ValueError as exc:
        raise CommandError(f"Could not use --skip. {exc}", returncode=2) from exc


class Command(BaseCommand):
    help = "Check a CSV without importing it or writing to the database."
    requires_system_checks = []

    def add_arguments(self, parser):
        add_arguments(parser)
        parser.add_argument("--model", metavar="APP.MODEL", help="Also use the rules of this model, like school.Student")
        parser.add_argument("--skip", action="append", default=[], metavar="COLUMN",
                            help="Ignore the model's rules for this column. Repeat for more columns.")

    def handle(self, *args, **options):
        rules = get_rules(options["model"], options["skip"])
        rules["required"] = [*options["required"], *rules.get("required", [])]
        try:
            issues = check(options["path"], unique=options["unique"], **rules)
        except (OSError, UnicodeError) as exc:
            raise CommandError(f"Could not read CSV: {exc}", returncode=2) from exc
        for issue in issues:
            self.stderr.write(str(issue))
        if issues:
            raise CommandError(f"{len(issues)} issue(s) found.")
        self.stdout.write("CSV passed.")
