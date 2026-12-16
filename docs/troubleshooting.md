# Troubleshooting

Here we maintain a list of known issues that cannot be resolved by
Relatics Toolkit and require manual intervention in either the Relatics data model,
the Relatics webservice or other Relatics locations.

This is simply a list of most common, unsolvable, issues in the Relatics Toolkit
package. If you either find a automated solution to these problems please open a
[pull request](https://github.com/nvvliet-croonwolterendros/relatics-toolkit/pulls)
with the proposed solution. If you encounter a problem which cannot be automatically
resolved please open an [issue](https://github.com/nvvliet-croonwolterendros/relatics-toolkit/issues)
describing the problem and if a solution is known please also link a
[pull request](https://github.com/nvvliet-croonwolterendros/relatics-toolkit/pulls)
so the docs here can be updated.

## Duplicate to-one relations

The duplicate to-one relations error occurs when the Relatics data model assumes
an element has a `*:1` relation with an R2Element but receives a
`*:n` relation instead. The way to resolve this issue is to either:

1. Change the Relatics data model to reflect the actual relation structure by
modifying the `*:1` relation in the data model to a `*:n` relation.
2. Keeping the `*:1` relation active in the data model but removing all `*:n` relations
so that each R1Instance only has one R2instance. This results in the relatics
data model matching the actual data by ensuring only `*:1` relations exist for
that element.

Expected error:

```python
RuntimeError: Duplicate to-one relations detected for the following (R1InstanceID, R2Element) combinations:
                               R1InstanceID   R2Element                             R2InstanceID
3      xxxxxxxx-xxxx-xxxx-xxxx-001dd8d702bc   Element_name  xxxxxxxx-xxxx-xxxx-xxxx-001dd8d702bc
12     xxxxxxxx-xxxx-xxxx-xxxx-001dd8d702bc   Element_name  xxxxxxxx-xxxx-xxxx-xxxx-001dd8d702bc
13     xxxxxxxx-xxxx-xxxx-xxxx-001dd8d702bc   Element_name  xxxxxxxx-xxxx-xxxx-xxxx-001dd8d702bc
3309   xxxxxxxx-xxxx-xxxx-xxxx-001dd8d702bc   Element_name  xxxxxxxx-xxxx-xxxx-xxxx-001dd8d702bc
3315   xxxxxxxx-xxxx-xxxx-xxxx-001dd8d702bc   Element_name  xxxxxxxx-xxxx-xxxx-xxxx-001dd8d702bc
10288  xxxxxxxx-xxxx-xxxx-xxxx-001dd8d702bc   Element_name  xxxxxxxx-xxxx-xxxx-xxxx-001dd8d702bc
10299  xxxxxxxx-xxxx-xxxx-xxxx-001dd8d702bc   Element_name  xxxxxxxx-xxxx-xxxx-xxxx-001dd8d702bc
14673  xxxxxxxx-xxxx-xxxx-xxxx-001dd8d702bc   Element_name  xxxxxxxx-xxxx-xxxx-xxxx-001dd8d702bc
14674  xxxxxxxx-xxxx-xxxx-xxxx-001dd8d702bc   Element_name  xxxxxxxx-xxxx-xxxx-xxxx-001dd8d702bc
15961  xxxxxxxx-xxxx-xxxx-xxxx-001dd8d702bc   Element_name  xxxxxxxx-xxxx-xxxx-xxxx-001dd8d702bc
15977  xxxxxxxx-xxxx-xxxx-xxxx-001dd8d702bc   Element_name  xxxxxxxx-xxxx-xxxx-xxxx-001dd8d702bc
```

## Invalid XML characters

Relatics allows the user to enter characters that are invalid in XML and are
not escaped. This allows for a functioning webservice for every other element
except the ones with such a character. The error message from the webservice API
also is rather vague. Relatics Toolkit will produce the following error:

```text
relatics_toolkit.ingestion.relatics_client.APIRequestError: API request failed
with status code 500: {"$type":"Relatics.Mvc.Models.Api.Errors.Error","Message":
"An unexpected error has occurred."}
```

This could indicate a lot of different relatics-side issues, one of the more
difficult to detect are the invalid XML characters. To determine if this indeed
is the cause if the issues, a manual request for the report must be executed.
This must be done through the report section of Relatics, there the suspected
element's ConfigurationOfRef must be entered and the XML file must be opened in
the browser. This will result in the browser displaying the following error message:

![Invalid XML](assets/invalid_xml.png)

To resolve this issue you must open the zip file and navigate to the column indicated
by the browser and resolve the row and resolve the issue. This unfortunately has
to be resolved in Relatics itself as the error occurs during the parsing of the
webservice before Relatics can send it, therefore it has to be resolved in the Relatics
data itself and no post-processing can resolve this automatically as of right now.

!!! info
    A method for Relatics toolkit is under devlopment that will show and point
    out the invalid XML characters. This will make it easier to identify which elements
    are responsible for throwing this error.
