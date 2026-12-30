# Label balance and assignment fairness

This page explains label balance against your own targets and whether assignments are shared fairly.

**Label balance.** The batch's **Label balance** page shows the
final label distribution (final boxes by label for a detection
batch, named as such) as counts and shares, and compares it with
target shares **you** enter — one `label=percent` line per label,
summing to 100. There is no default target and no sourced balance:
nothing is compared or exported before you enter yours, malformed,
repeated, out-of-range, or non-100-sum targets are refused by name,
and the CSV download carries final count/share, target, expected
count, and the count and percentage-point deltas per label. A final
label with no target line and a target label with no finals both
stay visible. The page also shows the spread of the finals:
Shannon entropy in bits (Shannon 1948,
https://doi.org/10.1002/j.1538-7305.1948.tb01338.x; H = -sum p log2 p
over the labels present), the effective number of labels 2^H, and
Pielou evenness (Pielou 1966, The measurement of diversity in
different types of biological collections, Journal of Theoretical
Biology 13, 131-144), the normalized entropy H/log2(k), observed
entropy as a share of the maximum for the labels present —
undefined with no finals and when one label is present, never
0 or 1.
Beside it, Simpson diversity (Simpson 1949,
https://doi.org/10.1038/163688a0) as Gini-Simpson 1 - sum p^2 over
the labels present, with inverse Simpson 1 / sum p^2 — undefined
with no finals. Brillouin diversity (Brillouin 1956; Magurran,
Measuring Biological Diversity, 2004) treats the finals as the
whole finite collection: (log2(N!) - sum log2(ni!)) / N in bits
over the labels present — undefined with no finals. Margalef
richness (Margalef 1958, Information theory in ecology, General
Systems 3, 36-71) is (S - 1) / ln(N) over the labels present,
richness scaled by the log of the final total — undefined with
no finals and at one final, and a true 0 when one label is
present over more. Menhinick richness (Menhinick 1964, A
comparison of some species-individuals diversity indices applied
to samples of field insects, Ecology 45, 859-861,
https://doi.org/10.2307/1934933) is S / sqrt(N) over the labels
present, richness scaled by the square root of the final total —
undefined with no finals. The bias-corrected Chao1 richness
estimate (Chao 1984, Nonparametric estimation of the number of
classes in a population, Scandinavian Journal of Statistics 11,
265-270) is S + f1(f1-1)/(2(f2+1)), S labels present, f1 labels
with one final and f2 labels with two, estimating how many
labels the finals may not have shown yet — undefined with no
finals. Fisher's alpha (Fisher, Corbet and Williams 1943, The
relation between the number of species and the number of
individuals in a random sample of an animal population,
Journal of Animal Ecology 12, 42-58,
https://doi.org/10.2307/1411) is the alpha solving
S = alpha ln(1 + N/alpha), S labels present and N the final
total, the log-series diversity of the finals — undefined
with no finals and when every final is its own label, where
no finite alpha solves it. Good's sample coverage
estimate (Good 1953, The population frequencies of
species and the estimation of population parameters,
Biometrika 40, 237-264) is 1 - f1/N, f1 labels with one
final and N the final total, estimating the share of
the next final expected to carry a label already seen
— undefined with no finals. Berger-Parker dominance (Berger and
Parker 1970, Diversity of planktonic foraminifera in deep-sea
sediments, Science 168, 1345-1347,
https://doi.org/10.1126/science.168.3937.1345) is the largest
final count divided by the final total, the share held by the
commonest label — undefined with no finals. McIntosh
evenness (McIntosh 1967, An index of diversity and the
relation of certain concepts to diversity, Ecology 48,
392-404) is (N - sqrt(sum ni^2)) / (N - N/sqrt(S)), S labels
present and N the final total, how evenly the finals spread
over the labels present — undefined with no finals and with
one label present, where the denominator is 0. Simpson
evenness (Simpson 1949,
https://doi.org/10.1038/163688a0; Magurran, Measuring
Biological Diversity, 2004) is inverse Simpson over the
labels present, (1 / sum p^2) / S, the effective label
count as a share of the labels present — undefined with
no finals, and a real 1 with one label present. Heip
evenness (Heip 1974, Journal of the Marine Biological
Association of the United Kingdom 54, 555-557,
https://doi.org/10.1017/S0025315400022736) is
(effective labels - 1) / (S - 1) over the labels
present, the Shannon effective count rescaled between
one label and all S — undefined with no finals and with
one label present, where the denominator is 0. Buzas-Gibson
evenness (Buzas and Gibson 1969, Science 163, 72-75) is
effective labels / S over the labels present, the Shannon
effective count as a share of the labels present —
undefined with no finals, and a real 1 with one label
present. The median final label share is the middle final
share percent over the labels present (the mean of the two
middle shares for an even count; NIST/SEMATECH e-Handbook
1.3.5.1, Measures of Location) — a target-only label stays
out of the median, undefined with no finals, and a real
100.0000% with one label present. The CSV
carries the same values and the
labels-present count. No
balanced/unbalanced band is sourced, so none is applied. The same
comparison prints as a clean sheet with
prepared/reviewed signature lines, and refuses without entered
targets like the CSV.

**Assignment fairness.** The batch's **Assignment fairness** page
shows each labeler's standing assignments (pending, submitted,
and rework; cancelled assignments are named beside the total and
never count as load, and gold and excluded tasks never enter) as
counts and actual shares of the batch's standing total, and
compares them with target shares **you** enter — one
`labeler=percent` line per labeler, summing to 100. There is no
default target and no sourced fair share: nothing is compared or
exported before you enter yours, malformed, repeated,
out-of-range, unknown-labeler, or non-100-sum targets are refused
by name, and the CSV download carries assigned count, actual
share, target, expected count, and the count and
percentage-point deltas per labeler, plus the total variation
distance between the actual and entered target distributions
(half the sum of absolute percentage-point differences over every
row; **undefined**, never 0, without standing assignments or when
any row has no entered target, because an omitted target is not
treated as 0, and no fair/unfair band is imposed), plus the
Herfindahl concentration of the actual shares (sum of squared
shares as fractions, 0 to 1, as in the Herfindahl-Hirschman index,
https://www.justice.gov/atr/herfindahl-hirschman-index) with the
effective number of labelers (its reciprocal), plus the Gini
coefficient of the standing counts over the rows shown (average
pairwise absolute difference normalized by twice the mean, as the
World Bank defines the Gini index,
https://databank.worldbank.org/metadataglossary/world-development-indicators/series/SI.POV.GINI;
0 is perfect equality), plus the Theil T inequality of the
standing counts over the rows shown (sum of share times
ln(rows times share), shares as fractions, after Theil (1967),
Economics and Information Theory,
https://en.wikipedia.org/wiki/Theil_index; 0 is perfect
equality and one labeler carrying all gives ln(rows)), plus the
Theil L (mean log deviation) of the standing counts over the
rows shown (mean of ln(mean count divided by count), the second
Theil measure beside Theil T, after Theil (1967), Economics and
Information Theory, https://en.wikipedia.org/wiki/Theil_index;
0 is perfect equality and a zero-count row makes it undefined,
never a large invented number), plus the
Hoover index of the standing counts over the rows shown (half
the sum of the absolute gap between the actual share and the
equal share 1/rows, so the share of assignments that would
have to move for equal load, after Hoover (1936), The
measurement of industrial localization,
https://en.wikipedia.org/wiki/Hoover_index; 0 is perfect
equality), plus the coefficient of variation of the standing
counts over the rows shown (population standard deviation
divided by the mean, the relative spread of Pearson (1896),
Philosophical Transactions of the Royal Society A 187,
253-318, https://en.wikipedia.org/wiki/Coefficient_of_variation;
0 is perfect equality), plus the Atkinson index of the standing
counts over the rows shown at inequality aversion epsilon = 1
(1 minus the geometric mean divided by the arithmetic mean,
after Atkinson (1970), On the measurement of inequality,
Journal of Economic Theory 2, 244-263,
https://en.wikipedia.org/wiki/Atkinson_index; 0 is perfect
equality and a zero-count row makes it exactly 1), plus Jain's
fairness index of the standing counts over the rows shown
((sum of counts) squared divided by rows times the sum of
squared counts, after Jain, Chiu & Hawe (1984), A Quantitative
Measure of Fairness and Discrimination for Resource Allocation
in Shared Computer Systems, DEC-TR-301,
https://en.wikipedia.org/wiki/Fairness_measure; 1 is perfect
equality and one labeler carrying all gives 1/rows), plus the
busiest-to-least load ratio of the standing counts over the
rows shown (the largest count divided by the smallest, so how
many times the least loaded labeler's load the busiest
carries; 1 is perfect equality and a zero-count row makes it
undefined, never a large invented number), plus the median
assigned count over the rows shown (the middle standing
count, or the mean of the two middle counts for an even
number of rows, after NIST/SEMATECH e-Handbook 1.3.5.1,
https://www.itl.nist.gov/div898/handbook/eda/section3/eda351.htm;
a zero-count row still counts as a row and no typical-load
target is imposed), all
**undefined**, never 0, without
standing assignments and with no concentration or fair/unfair
band imposed. A labeler with assignments
but no target line and a targeted labeler with no assignments
both stay visible, and the actual share is **undefined**, never
0, when the batch has no standing assignments. The **Printable
assignment fairness sheet** carries the same comparison for paper
or PDF and refuses by name before targets are entered.

Sources: the verified references are collected in
[sources.md](sources.md).
