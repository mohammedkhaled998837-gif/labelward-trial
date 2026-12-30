## Safety of the local screen

This page explains how the local screen is protected against other sites and foreign requests.

Every form carries a CSRF token validated server-side, and POSTs with
a foreign `Origin` or `Host` are rejected, so another site open in the
same browser cannot drive the local screen. Reads are guarded the
same way: any request whose `Host` is not this screen's local address
— missing, malformed, repeated, or another site's name resolving to
this machine — is refused by name with nothing read, so labeler
names, final labels and reports cannot be read through a rebound
name. A field sent more than once with different values is refused
by name with nothing saved, because taking one of the values would
silently drop the other; the assignment form's labeler checkboxes
are the one multi-value field. A blank value sent in a form is read
as typed, not dropped: a confirmation checkbox sent blank refuses
by name instead of reading as unticked, and a field sent once blank
and once with a value is the ambiguous repeat above, refused with
nothing saved. The same refusal covers a repeated
upload file with different content, one name sent as both a field
and a file, and a link parameter sent twice with different values.
A malformed or repeated `Content-Length` is likewise refused by
name instead of dropping the connection, and one submission is
limited to 64 MiB: a larger body is refused by name (413) before
any of it is read, with nothing saved — split the file and upload
again. If the client disconnects mid-submission, the partial body
is refused by name with nothing saved, and the disconnect is noted
in one quiet line on the server instead of an error traceback.

The printable batch instructions citation sheet and every batch
instructions CSV row (`median_assignments_per_cited_version`) show
the median assignment count per instruction version cited by the
batch's assignments — the middle count, or the mean of the two
middle counts for an even cited-version count, each cited version
weighted equally (NIST/SEMATECH e-Handbook 1.3.5.1). A version no
assignment cites is not invented as a zero, no cited version at
all is undefined, never zero, and no typical assignment count is
imposed.

Sources: the verified references are collected in
[sources.md](sources.md).
