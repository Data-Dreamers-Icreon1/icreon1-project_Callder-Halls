// Where the focus goes when the control that was pressed leaves the page (BUILD-SPEC 2.4, a11y (b)). A press that
// answers by replacing its own button (a question asked in its place, a form put away once it is saved, an offered
// question that becomes its answer) left the focus on the page's body: a keyboard user started again from the top,
// and a screen reader said nothing. The result then takes the focus, and only then: a control that is still on the
// page keeps it.

/** Give the focus to `to()` when nothing has it now (the pressed control is gone). Looked at now and twice more,
    because the control may leave a moment later, when the page has asked the service again. */
export function focusIfLost(to: () => HTMLElement | null | undefined) {
  const look = () => {
    const now = document.activeElement;
    if (!now || now === document.body || !now.isConnected) to()?.focus();
  };
  look();
  window.setTimeout(look, 0);
  window.setTimeout(look, 250);
}
