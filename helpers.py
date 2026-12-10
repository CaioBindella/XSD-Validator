"""Funções auxiliares de texto e limpeza de arquivos.

Reúne utilitários genéricos: remoção de relatórios antigos, sanitização de
nomes de pasta e o enriquecimento das mensagens de erro do lxml.
"""

import os
import re

from config import PROCESSED_FOLDER


def clean_old_csvs():
    """Remove arquivos CSV antigos para não acumular no servidor."""
    if os.path.exists(PROCESSED_FOLDER):
        for file in os.listdir(PROCESSED_FOLDER):
            if file.endswith('.csv'):
                os.remove(os.path.join(PROCESSED_FOLDER, file))


def sanitize_folder_name(name):
    """Sanitizes the error reason."""
    safe_name = re.sub(r'[\\/*?:"<>|]', "", name)
    safe_name = safe_name.replace('\n', ' ').replace('\r', '')
    return safe_name[:80].strip()


def enhance_error_message(msg, trial_element=None):
    """Intercepts native lxml messages and adds dynamic explanatory tips in English.

    intercepta a mensagem crua do lxml e, quando reconhece o
    padrão de "elemento inesperado", devolve uma dica mais clara — diferenciando
    o caso de tag duplicada do caso de tag faltando/fora de ordem.
    """
    # Container que chegou sem a subtag obrigatória, ex:
    # <health_condition_code> </health_condition_code>. Acontece com os
    # containers marcados como 'error' em EMPTY_CONTAINERS_POLICY, que de
    # propósito não são autocorrigidos.
    missing_child = re.search(
        r"Element '([^']+)': Missing child element\(s\)\. Expected is \( ([^ ]+) \)", msg
    )
    if missing_child:
        parent_tag = missing_child.group(1)
        child_tag = missing_child.group(2)
        base = (f"Missing Required Subtag: The container &lt;{parent_tag}&gt; has no "
                f"&lt;{child_tag}&gt; subtag.")

        # <ethics_review> tem 6 subtags obrigatórias. A forma "sem valor" que a
        # ICTRP pede é o bloco inteiro com as subtags vazias, não uma subtag
        # isolada. Cobre tanto <ethics_reviews> sem <ethics_review> quanto um
        # <ethics_review> incompleto.
        if 'ethics_review' in (parent_tag, child_tag):
            from field_rules import ETHICS_REVIEW_SUBTAGS
            empty_subtags = "".join(f"&lt;{tag}/&gt;" for tag in ETHICS_REVIEW_SUBTAGS)
            return (f"{base} [TIP: Every &lt;ethics_reviews&gt; needs at least one complete "
                    f"&lt;ethics_review&gt;. If there is no ethics review data, send all subtags empty: "
                    f"&lt;ethics_reviews&gt;&lt;ethics_review&gt;{empty_subtags}"
                    f"&lt;/ethics_review&gt;&lt;/ethics_reviews&gt;.]")

        # secondary_id também tem campos obrigatórios próprios, então não faz
        # sentido sugerir a versão vazia.
        if child_tag == 'secondary_id':
            return f"{base} [TIP: Add a complete &lt;{child_tag}&gt; block inside &lt;{parent_tag}&gt;.]"

        return (f"{base} [TIP: If there is no value, send the empty subtag: "
                f"&lt;{parent_tag}&gt;&lt;{child_tag}/&gt;&lt;/{parent_tag}&gt;.]")

    match = re.search(r"Element '([^']+)': This element is not expected\. Expected is \( ([^ ]+) \)", msg)

    if match:
        tag_found = match.group(1)
        tag_expected = match.group(2)

        if trial_element is not None:
            ocorrencias = trial_element.findall(f".//{tag_found}")
            if len(ocorrencias) > 1:
                return (f"Duplicated Tag: The tag &lt;{tag_found}&gt; is duplicated. "
                        f"It can only appear once in this block. "
                        f"[TIP: Remove the extra &lt;{tag_found}&gt; tag.]")

        return (f"Missing or Misplaced Tag: The system required the tag &lt;{tag_expected}&gt; "
                f"in this position, but found &lt;{tag_found}&gt;. "
                f"[TIP: Check if you deleted the &lt;{tag_expected}&gt; tag or placed it in the wrong order.]")

    return msg
