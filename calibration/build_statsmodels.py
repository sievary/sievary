"""Build a pinned statsmodels checkout and attest its local review installation."""

from build_review_wheel import build as build_review_wheel
from build_review_wheel import main


def build(commit, root, reference):
    return build_review_wheel("statsmodels", commit, root, reference)


if __name__ == "__main__":
    main("statsmodels")
