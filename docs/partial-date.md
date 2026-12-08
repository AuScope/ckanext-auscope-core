# Partial-date picker

Use the shared Core snippet in a field that accepts YYYY, YYYY-MM or YYYY-MM-DD.
The consumer owns the label, help, validation and metadata. The snippet loads
its own webassets bundles and submits a single text input named by the caller.

```jinja
{% snippet 'snippets/auscope_core/partial_date.html',
    id='field-start', name='start', label=_('Start date'),
    value=data.get('start', ''), required=false %}
```

The snippet accepts optional input `attrs` and a `placeholder`. Set `required`
to hide the calendar's Clear button. Pass a native `required` attribute via
`attrs` if the surrounding form uses browser constraint validation.

Year, Month and Full date choose the precision of the next selection. Manual
entry and saved values retain their precision, and reopening the calendar uses
the current value to set the view. The title in the popup navigates from days
to months and then to years. The calendar button and popup controls are
reachable with Tab. Use arrow keys within the date cells, Enter or Space to
select, and Escape to return focus to the calendar button.

The datepicker uses the native Popover API for dismissal and for displaying
the calendar above enclosing cards. The text input works in browsers without
Popover support and when JavaScript is unavailable.
