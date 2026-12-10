class ValidationError(Exception):
    pass


def validate_age(age):
    if not isinstance(age, int):
        raise TypeError(f"age must be int, got {type(age).__name__}")
    if age < 0:
        raise ValidationError("age cannot be negative")
    if age > 150:
        raise ValidationError("age exceeds maximum")
    return age


def validate_score(score):
    if not isinstance(score, (int, float)):
        raise TypeError(f"score must be numeric, got {type(score).__name__}")
    if score < 0 or score > 100:
        raise ValidationError("score must be between 0 and 100")
    return float(score)


def process_student(age, score):
    """
    Validate and return (age, score).
    Raises TypeError for wrong types, ValueError for out-of-range values.
    """
    try:
        a = validate_age(age)
        s = validate_score(score)
        return (a, s)
    except ValidationError as e:
        raise ValueError(str(e))
