-- PostgreSQL, uniquement dans une base de démonstration vierge.
CREATE SCHEMA meridien;
CREATE TABLE meridien.web (
    day date NOT NULL,
    country text NOT NULL,
    doc_id integer PRIMARY KEY,
    kind text NOT NULL CHECK (kind IN ('sale', 'credit')),
    amount_pence bigint NOT NULL CHECK (amount_pence >= 0),
    units integer NOT NULL CHECK (units > 0),
    lines integer NOT NULL CHECK (lines > 0)
);
CREATE TABLE meridien.retail (
    month date NOT NULL CHECK (EXTRACT(DAY FROM month) = 1),
    sector text NOT NULL,
    index10 integer NOT NULL CHECK (index10 > 0),
    PRIMARY KEY (month, sector)
);
