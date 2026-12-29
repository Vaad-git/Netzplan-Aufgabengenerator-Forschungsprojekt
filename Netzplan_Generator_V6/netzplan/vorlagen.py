"""Redundanzfreie V6-Strukturen. Die ersten n - 1 Kanten bilden die Grundstruktur."""

VORLAGEN = {
    "Einfach": (
        ("BAEDFC", (
            "AF", "BA", "FC", "DF", "ED",
            "BE",
        )),
        ("FABCDGE", (
            "AE", "FB", "BG", "BD", "CE", "FC",
            "GE", "FA",
        )),
        ("FGBCDHAE", (
            "CH", "FD", "HA", "GC", "DE", "BH", "AE",
            "FB",
        )),
        ("EFABCD", (
            "EB", "FC", "CD", "BD", "FA",
            "EA",
        )),
        ("AFDEBGHC", (
            "EB", "AC", "DG", "FE", "FD", "GH", "HC",
        )),
    ),
    "Mittel": (
        ("EBHGDFAIC", (
            "GF", "BG", "IC", "DA", "EH", "AI", "HA", "GD",
            "EB", "FC",
        )),
        ("EBDICFHAGJ", (
            "IF", "DG", "AJ", "EI", "HA", "CH", "BC", "EB", "DJ",
            "AG", "IJ", "ED",
        )),
        ("FGHAEIBDKCJ", (
            "EC", "DJ", "AD", "FI", "HE", "IB", "BK", "GK", "FA", "CJ",
            "AB", "KC",
        )),
        ("JLHIAGCKBEDF", (
            "AK", "KE", "HB", "JC", "IG", "BD", "LI", "CB", "EF", "HA", "GC",
            "IF", "LH",
        )),
        ("CGJAHIBEFD", (
            "IE", "CB", "AF", "ED", "CA", "JH", "JI", "GE", "HB",
            "GA", "HF",
        )),
    ),
    "Schwer": (
        ("KMEHJAFGBCLDI", (
            "JA", "MJ", "AB", "KH", "EL", "DI", "HF", "JG", "FD", "KE", "GL", "FC",
            "MH", "BD", "CI",
        )),
        ("ELBFJADGKMHINC", (
            "GN", "EJ", "HC", "FM", "JD", "LF", "BA", "AH", "LB", "AI", "FK", "DN", "BG",
            "GH", "KI", "JC",
        )),
        ("EFGJBHMNOILAKDC", (
            "HI", "BL", "MC", "EM", "IA", "LD", "JN", "GH", "NK", "FB", "OL", "EO", "AD", "NC",
            "IK", "JH", "EB", "DC",
        )),
        ("AKPFJLBCGHMEINDO", (
            "LC", "BN", "HD", "AL", "KJ", "ME", "PH", "EO", "FG", "JH", "CN", "AF", "MI", "JM", "BI",
            "FD", "GO", "JB", "ID",
        )),
        ("FHLNBDGIJMACEK", (
            "NM", "LB", "JA", "ME", "EK", "HJ", "IC", "FI", "FG", "AK", "ND", "IA", "BE",
            "LM", "HB", "JC",
        )),
    ),
}
