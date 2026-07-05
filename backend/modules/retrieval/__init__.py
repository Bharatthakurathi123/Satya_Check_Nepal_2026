# Evidence-retrieval package.
#
#   backends.py — individual search engines (DDGS, RSS news, Wikipedia…)
#   queries.py  — claim → search-query expansion
#   ranking.py  — URL normalization + TF-IDF relevance ranking
#
# modules/web_retriever.py composes these mixins into WebRetriever and owns
# the async retrieve_evidence orchestration.
