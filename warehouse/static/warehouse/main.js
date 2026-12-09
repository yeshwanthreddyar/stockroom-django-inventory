(() => {
    const form = document.querySelector("[data-invoice-form]");
    if (!form) return;
    const add = form.querySelector("[data-add-line]");
    const total = form.querySelector("[name=items-TOTAL_FORMS]");
    const lines = form.querySelector("[data-lines]");
    const template = form.querySelector("[data-line-template]");
    const sync = () => {
        add.hidden = false;
        add.disabled = Number(total.value) >= 8;
    };
    add.addEventListener("click", () => {
        const index = Number(total.value);
        if (!Number.isInteger(index) || index >= 8) return;
        const fragment = template.content.cloneNode(true);
        const fields = fragment.querySelectorAll("[name], [id], [for], [aria-describedby]");
        for (const node of fields) {
            for (const key of ["name", "id", "for", "aria-describedby"]) {
                if (node.hasAttribute(key)) node.setAttribute(key, node.getAttribute(key).replaceAll("__prefix__", String(index)));
            }
        }
        const product = fragment.querySelector("select");
        lines.appendChild(fragment);
        total.value = index + 1;
        sync();
        if (product) product.focus();
    });
    sync();
})();
