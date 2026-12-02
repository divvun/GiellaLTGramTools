from pathlib import Path

DEV_LENGTH = 7
LANG_LENGTH = 3


def to_runtime(spec: Path, variant: str | None) -> str:
    """Convert a divvun-checker spec and variant to a runtime command.

    Args:
        spec (Path): Path to the divvun-checker spec. The name of the spec is either
            `pipespec.xml` or `<xxx>.zcheck`.
        variant (str | None): Variant string.
            The variant string is `<xxx>gram-dev`, `<xxx>gram` or `<xxx>gramrelease

        <xxx> is a language code of length 3, e.g. `sme`, `nob`, `nno`, `smj`, `sms`.

    Raises:
        ValueError: If the variant string is not in the expected format.

    Returns:
        str: The runtime command.
    """
    if variant is not None and len(variant) not in [7, 11, 14]:
        raise ValueError(
            f"Unexpected variant string {variant}"
            "Expected format: <xxx>gram-dev, <xxx>gram or <xxx>gramrelease"
        )

    rt_path = (
        spec.parent
        if spec.name == "pipespec.xml"
        else spec.with_name("bundle.drb")
    )

    if variant is None or variant.endswith("release"):
        return f"divvun-runtime run --path {rt_path}"

    if variant.endswith("gram-dev") and not rt_path.suffix == ".drb":
        return f"divvun-runtime run --path {rt_path} --pipeline local-test"

    return (
        f"divvun-runtime run --path {rt_path} --pipeline {variant[:LANG_LENGTH]}-gram"
    )
