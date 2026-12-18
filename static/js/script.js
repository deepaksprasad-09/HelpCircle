
document.addEventListener("DOMContentLoaded", function () {

    // Registration role selection
    const roleSelect = document.getElementById("role");
    const organizationField = document.getElementById("organizationField");
    const organizationInput = document.getElementById("organization");

    if (roleSelect && organizationField) {

        function toggleOrganization() {

            const isProvider = roleSelect.value === "provider";

            organizationField.hidden = !isProvider;

            if (organizationInput) {
                organizationInput.required = isProvider;
            }
        }

        roleSelect.addEventListener("change", toggleOrganization);

        toggleOrganization();
    }


    // Opportunity payment selection
    const paymentType = document.getElementById("paymentType");
    const paymentFields = document.getElementById("paymentFields");

    if (paymentType && paymentFields) {

        const amount = paymentFields.querySelector(
            '[name="payment_amount"]'
        );

        const basis = paymentFields.querySelector(
            '[name="payment_basis"]'
        );

        function togglePaymentFields() {

            const isPaid = paymentType.value === "Paid";

            paymentFields.style.display = isPaid ? "block" : "none";

            if (amount) {
                amount.required = isPaid;
            }

            if (basis) {
                basis.required = isPaid;
            }
        }

        paymentType.addEventListener("change", togglePaymentFields);

        togglePaymentFields();
    }

});
