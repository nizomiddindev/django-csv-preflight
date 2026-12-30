"""Read CSV rules from a Django model. Only the Django command imports this module."""
from functools import partial

from django.core.exceptions import ValidationError
from django.db.models import NOT_PROVIDED


def rules_from_model(model, skip=()):
    """Return ``validate`` arguments for the model's columns.

    Relations are skipped because checking them would query the database. The names in ``skip``
    get no rules either, and a name that is not a field of the model raises ``ValueError``.
    """
    # Relations count as fields here, so naming one in ``skip`` is allowed.
    names = {field.name for field in [*model._meta.fields, *model._meta.many_to_many]}
    unknown = [name for name in dict.fromkeys(skip) if name not in names]
    if unknown:
        raise ValueError(f"Not a field of {model._meta.label}: {', '.join(unknown)}")
    fields = [field for field in model._meta.concrete_fields if not field.is_relation and field.name not in skip]
    return {
        "required": [field.name for field in fields if _is_required(field)],
        "unique_if_present": [field.name for field in fields if field.unique],
        "checks": {field.name: partial(_find_errors, field) for field in fields},
    }


def _is_required(field):
    has_db_default = getattr(field, "db_default", NOT_PROVIDED) is not NOT_PROVIDED  # Django 5.0+
    return field.editable and not (field.blank or field.has_default() or has_db_default)


def _find_errors(field, value):
    try:
        field.clean(value, None)
    except ValidationError as exc:
        return exc.messages
    except (TypeError, ValueError) as exc:  # ArrayField raises these for bad text.
        return [str(exc)]
    return []
