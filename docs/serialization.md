# Serialization of objects

## Quantity units in JSON

A quantity usually stores its unit as a string. If an application infers a
prefix from that string, another application may read it differently. For
example, `hh` can mean a hectohour to an SI application and a hand to an
application that also imports US units.

For these prefixed units, the encoder keeps the `unit` string for display and
adds `unit_definition` with the prefix powers and unit factors. A factor
with no name is identified by its registered symbol. Both
`MeasuredJSONDecoder` and Pydantic use that definition when present. Import
the systems that define the factors before decoding.

If the writer cannot recover the unit from its spelling, it stores a unit
object in `unit`. Older payloads with just a string still use the reader’s
registered symbols. An ambiguous string alone cannot identify which unit the
writer meant.

# Reference
## `measured.json`
::: measured.json
