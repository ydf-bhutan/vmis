# Control geometry

Controls use the **Base Nova** style configured in `components.json`. Its official
[Button](https://ui.shadcn.com/r/styles/base-nova/button.json),
[Input](https://ui.shadcn.com/r/styles/base-nova/input.json),
[Select](https://ui.shadcn.com/r/styles/base-nova/select.json) and
[Input Group](https://ui.shadcn.com/r/styles/base-nova/input-group.json) definitions
are the reference for default heights and radii.

| Control / variant                                                | Default height                   |
| ---------------------------------------------------------------- | -------------------------------- |
| Input, input group, default select, default button / icon button | 32px                             |
| Small button / icon button, small select                         | 28px                             |
| Extra-small button / icon button                                 | 24px                             |
| Large button / icon button                                       | 36px                             |
| Textarea                                                         | 64px minimum; grows with content |

Regular controls use `rounded-lg`; compact variants use the upstream radius
expressions. These resolve through the existing theme tokens in `app/globals.css`
instead of page-specific pixel radii. Use the component's `size` variants for
compact or large actions. Keep page classes for layout, colors and content rather
than overriding height or corner geometry.

Joined date fields retain their shared edge; borderless inputs inside input groups
fill the parent's content area. Phone groups clip autofill backgrounds inside
their border. Media tiles, calendar cells and other content-sized surfaces keep
their layout dimensions. These are structural containers rather than standard
single-line form controls. Brand colors, solid destructive buttons, pending states
and keyboard behavior remain part of the existing application contract.
