"""RUES: the legal representative's name can wrap onto the line below.

RUES prints CARGO and NOMBRE as two columns. When the name does not fit, it
continues on the next line, beside the rest of the role ("Legal") or indented
under the name column. Two real layouts broke the extracted name:

- Format A dropped the wrapped part ("Laura Marcela" instead of
  "Laura Marcela Rincon Tovar").
- Format D kept reading uppercase words past the name and swallowed the next
  section's heading ("Andrea Juliana Salcedo Certifica Facultades").

The name goes to the watchlist screening, so a wrong name weakens the match.

The texts below keep RUES' real layout (spacing, line breaks, headings); the
names and ID numbers are made up.
"""

from app.services.co_rues_service import _parse_legal_rep

FORMAT_A_WRAPPED = """La sociedad tendrá un Representante Legal. Además, la sociedad tendrá un (1) suplente y un (1) representante legal para efectos especiales.
Por  Documento  Privado  del  23 de septiembre de 2016, de Asamblea de
Accionistas,  inscrita  en esta Cámara de Comercio el 26 de septiembre
de 2016 con el No. 02143367 del Libro IX, se designó a:
.
CARGO             NOMBRE                    IDENTIFICACIÓN
.
Representante     Laura            Marcela  C.C. No. 10000001
Legal             Rincon Tovar
.
Por  Acta  No.  18  del 15 de septiembre de 2023, de Accionista Único,
inscrita en esta Cámara de Comercio el 26 de septiembre de 2023 con el
No. 03020861 del Libro IX, se designó a:
.
CARGO             NOMBRE                    IDENTIFICACIÓN
.
Representante     Diego    Ivan     Mora    C.C. No. 10000002
Legal Suplente    Cuesta
.
Representante     Hugo   Alberto   Ramos    C.C. No. 10000003
Legal        De   Leon
Asuntos
Especiales
.
La sociedad será gerenciada, administrada y representada legalmente ante terceros por el Representante Legal.
"""

FORMAT_D_WRAPPED = """CERTIFICA

REPRESENTANTE LEGAL: La sociedad tendrá un (1) Representante legal.

CERTIFICA

                         REPRESENTANTES LEGALES

Por Documento Privado del 17 de noviembre de 2026, de los Accionistas,
inscrito(a) en esta Cámara de Comercio el 19 de noviembre de 2026, con
el No.44795 del Libro IX, se designó a:

CARGO                      NOMBRE                    IDENTIFICACION
REPRESENTANTE LEGAL ANDREA JULIANA C.C. 1.000.000.004
                           SALCEDO
CERTIFICA

            FACULTADES Y LIMITACIONES DEL REPRESENTANTE LEGAL

FUNCIONES Y FACULTADES DEL REPRESENTANTE LEGAL: En desarrollo de lo
estipulado en los artículos 99 y 196 del Código de Comercio son
funciones y facultades del Representante Legal de la compañía las
siguientes:
"""


def test_format_a_reads_the_wrapped_part_of_the_name():
    rep = _parse_legal_rep(FORMAT_A_WRAPPED)

    assert rep is not None
    assert rep.name == "Laura Marcela Rincon Tovar"
    assert rep.id_type == "C.C."
    assert rep.id_number == "10000001"
    assert rep.role == "Representante Legal"


def test_format_d_stops_the_name_before_the_next_heading():
    rep = _parse_legal_rep(FORMAT_D_WRAPPED)

    assert rep is not None
    assert rep.name == "Andrea Juliana Salcedo"
    assert rep.id_type == "C.C."
    assert rep.id_number == "1000000004"
    assert rep.role == "Representante Legal Principal"


def test_format_d_keeps_a_wrapped_name_beside_principal():
    text = (
        "CARGO NOMBRE IDENTIFICACION\n"
        "REPRESENTANTE LEGAL JUAN DAVID PEREZ C.C. 1.000.005\n"
        "PRINCIPAL           GOMEZ\n"
        "\n"
        "CERTIFICA\n"
    )

    rep = _parse_legal_rep(text)

    assert rep is not None
    assert rep.name == "Juan David Perez Gomez"
    assert rep.id_number == "1000005"


def test_format_a_name_that_fits_on_one_line_is_unchanged():
    text = (
        "CARGO             NOMBRE                    IDENTIFICACIÓN\n"
        ".\n"
        "Representante     Laura Rincon             C.C. No. 10000001\n"
        "Legal\n"
        ".\n"
        "Por Acta No. 5 del 2 de enero de 2024\n"
    )

    rep = _parse_legal_rep(text)

    assert rep is not None
    assert rep.name == "Laura Rincon"
    assert rep.id_number == "10000001"


def test_free_text_right_under_the_entry_is_not_part_of_the_name():
    text = (
        "CARGO             NOMBRE                    IDENTIFICACIÓN\n"
        "Representante     Laura Marcela            C.C. No. 10000001\n"
        "Legal             Rincon Tovar\n"
        "                  La sociedad tendra un gerente\n"
    )

    rep = _parse_legal_rep(text)

    assert rep is not None
    assert rep.name == "Laura Marcela Rincon Tovar"


def test_next_entry_indented_under_the_name_is_not_part_of_the_name():
    text = (
        "CARGO NOMBRE IDENTIFICACION\n"
        "REPRESENTANTE LEGAL JUAN DAVID PEREZ C.C. 1.000.005\n"
        "                    GOMEZ\n"
        "                    REPRESENTANTE LEGAL SUPLENTE ANA RUIZ C.C. 1.000.006\n"
    )

    rep = _parse_legal_rep(text)

    assert rep is not None
    assert rep.name == "Juan David Perez Gomez"


def test_role_connector_y_is_not_part_of_the_name():
    # Real layout: the CARGO column reads "Representante Legal Para Asuntos
    # Judiciales Y Administrativos" while the surname wraps beside "Legal Para".
    text = (
        "CARGO             NOMBRE                    IDENTIFICACIÓN\n"
        ".\n"
        "Representante     Ana  Maria Lopez   C.C. No. 10000007         \n"
        "Legal      Para   Rios                                           \n"
        "Asuntos                                                               \n"
        "Judiciales    Y                                                       \n"
        "Administrativos                                                       \n"
        ".\n"
    )

    rep = _parse_legal_rep(text)

    assert rep is not None
    assert rep.name == "Ana Maria Lopez Rios"
    assert rep.id_number == "10000007"


def test_id_line_tail_is_part_of_the_name():
    text = (
        "CARGO NOMBRE IDENTIFICACION\n"
        "REPRESENTANTE LEGAL JUAN DAVID PEREZ C.C. 1.000.005 PRINCIPAL GOMEZ\n"
        "\n"
        "CERTIFICA\n"
    )

    rep = _parse_legal_rep(text)

    assert rep is not None
    assert rep.name == "Juan David Perez Gomez"


def test_lowercase_particles_in_a_wrapped_name_are_kept():
    text = (
        "CARGO             NOMBRE                    IDENTIFICACIÓN\n"
        "Representante     Laura Marcela            C.C. No. 10000001\n"
        "Legal             Rincon de la Cruz\n"
        ".\n"
    )

    rep = _parse_legal_rep(text)

    assert rep is not None
    assert rep.name == "Laura Marcela Rincon de la Cruz"


def test_sub_role_in_parentheses_beside_the_wrapped_name_is_skipped():
    text = (
        "CARGO             NOMBRE                    IDENTIFICACIÓN\n"
        "Representante     Laura Marcela            C.C. No. 10000001\n"
        "Legal (Gerente)   Rincon Tovar\n"
        ".\n"
    )

    rep = _parse_legal_rep(text)

    assert rep is not None
    assert rep.name == "Laura Marcela Rincon Tovar"
    assert rep.role == "Representante Legal (Gerente)"


def _format_d_with_line_under_the_name(line: str) -> str:
    return (
        "CARGO                      NOMBRE                    IDENTIFICACION\n"
        "REPRESENTANTE LEGAL ANDREA JULIANA C.C. 1.000.000.004\n"
        "                           SALCEDO\n"
        f"{line}\n"
    )


def test_indented_heading_ends_the_name():
    text = _format_d_with_line_under_the_name("                           CERTIFICA")

    assert _parse_legal_rep(text).name == "Andrea Juliana Salcedo"


def test_indented_next_entry_without_its_id_on_the_line_ends_the_name():
    text = _format_d_with_line_under_the_name(
        "                           REPRESENTANTE LEGAL SUPLENTE\n"
        "                           ANA RUIZ                  C.C. 1.000.006"
    )

    assert _parse_legal_rep(text).name == "Andrea Juliana Salcedo"


def test_indented_uppercase_paragraph_ends_the_name():
    text = _format_d_with_line_under_the_name("                           LA SOCIEDAD TENDRA UN GERENTE")

    assert _parse_legal_rep(text).name == "Andrea Juliana Salcedo"


def test_indented_line_with_a_lowercase_word_ends_the_name():
    text = _format_d_with_line_under_the_name("                           QUIEN ejercera el cargo")

    assert _parse_legal_rep(text).name == "Andrea Juliana Salcedo"


def test_indented_line_with_a_number_ends_the_name():
    text = _format_d_with_line_under_the_name("                           2016")

    assert _parse_legal_rep(text).name == "Andrea Juliana Salcedo"


def test_blank_line_ends_the_name():
    text = _format_d_with_line_under_the_name("\n                           JUNTA DIRECTIVA")

    assert _parse_legal_rep(text).name == "Andrea Juliana Salcedo"
