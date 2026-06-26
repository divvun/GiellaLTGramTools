from pathlib import Path

DEV_LENGTH = 7
LANG_LENGTH = 3


def to_runtime(spec: Path, variant: str | None) -> str:
    if variant is not None:
        if spec.name == "pipespec.xml" and variant.endswith("gram-dev"):
            return (
                f"divvun-runtime run -p {spec.with_name('pipeline.ts')} -P local-test"
            )
        elif spec.name.endswith(".zcheck") or spec.name == "pipespec.xml":
            without_dev = variant.replace("-dev", "")
            rt_variant = (
                f"{without_dev[:LANG_LENGTH]}-{without_dev[LANG_LENGTH:DEV_LENGTH]}-{without_dev[DEV_LENGTH:]}"
                if len(variant) > DEV_LENGTH
                else f"{without_dev[:LANG_LENGTH]}-{without_dev[LANG_LENGTH:]}"
            )
            return f"divvun-runtime run -p {spec.parent} -P variant={rt_variant}"
        else:
            return f"divvun-runtime run -p {spec} -P variant={variant}"

    return f"divvun-runtime run -p {spec}"
