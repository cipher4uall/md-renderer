# Figure Caption Test Document

## Basic Figure

Here is a figure with a caption:

![Wing planform area diagram](https://upload.wikimedia.org/wikipedia/commons/thumb/8/86/Planform.svg/440px-Planform.svg.png)

The figure above should be wrapped in a `<figure>` element with a `<figcaption>`.

## Multiple Figures

Another image with alt text:

![Aerodynamic forces on an airfoil](https://upload.wikimedia.org/wikipedia/commons/thumb/9/98/Lift_coefficient_curves.svg/440px-Lift_coefficient_curves.svg.png)

And a decorative image without alt text (should NOT get a figure wrapper):

![](https://example.com/decorative.png)

## Inline image in a paragraph

This paragraph has an inline image ![tiny icon](https://example.com/icon.png) that should NOT be wrapped in a figure.

## Math still works

$$L = C_L \cdot \frac{1}{2} \rho V^2 S$$

## Table still works

| Feature | Value |
|---------|-------|
| Wing area | $30.69$ m² |
| Lift coefficient | 1.2 |