import arxiv

q = 'cat:cs.IT AND "information theory"'
search = arxiv.Search(query=q, max_results=10, sort_by=arxiv.SortCriterion.SubmittedDate, sort_order=arxiv.SortOrder.Descending)
res = list(search.results())
print('Query:', q)
print('Results:', len(res))
for i, r in enumerate(res, 1):
    print(i, r.title)