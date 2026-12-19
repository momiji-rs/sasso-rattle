"""An untimed oracle check in a separate disposable compiler tree."""
import shutil
from builtin_source import BUILD, replace

if __name__ == "__main__":
    dest = BUILD / "value-remainder-src"
    shutil.copytree(BUILD / "value-numeric-src", dest, dirs_exist_ok=True)
    replace(dest, "eval/binop.rs", "    a - b * (a / b).floor()", """    // Avoid rounding the quotient to an integer before finding the
    // remainder. Preserve the existing checks for zero and infinity.
    // Measure the nonnegative remainder before adjusting the sign.
    // With two negative operands the two rounding steps are observable.
    let r = a.rem_euclid(b);
    if r == 0.0 {
        0.0
    } else if b.is_sign_negative() {
        r + b
    } else {
        r
    }""")
