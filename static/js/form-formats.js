/* ==========================================================================
   Formateo automático y validación en cliente — Taller Mecánico
   ========================================================================== */

(function () {
    'use strict';

    const PATTERNS = {
        telefonoHn: /^\+504 \d{4}-\d{4}$/,
        placaHn: /^[A-Z]{3}-\d{4}$/,
        vin: /^[A-HJ-NPR-Z0-9]{17}$/,
        correo: /^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/,
        monto: /^\d+(\.\d{1,2})?$/
    };

    function formatTelefonoHn(rawValue) {
        let digits = rawValue.replace(/\D/g, '');

        // Si ya incluye el código de país 504 al inicio, retirarlo para extraer los 8 dígitos locales
        if (rawValue.trim().startsWith('+504') || digits.startsWith('504')) {
            digits = digits.slice(3);
        }

        digits = digits.slice(0, 8);

        if (digits.length === 0) {
            return '';
        }
        if (digits.length <= 4) {
            return '+504 ' + digits;
        }
        return '+504 ' + digits.slice(0, 4) + '-' + digits.slice(4);
    }

    function formatPlacaHn(rawValue) {
        const clean = rawValue.toUpperCase().replace(/[^A-Z0-9]/g, '');
        let letters = '';
        let numbers = '';

        for (const ch of clean) {
            if (letters.length < 3) {
                if (/[A-Z]/.test(ch)) {
                    letters += ch;
                }
            } else if (numbers.length < 4) {
                if (/[0-9]/.test(ch)) {
                    numbers += ch;
                }
            }
        }

        if (letters.length === 3 && numbers.length > 0) {
            return letters + '-' + numbers;
        }
        return letters;
    }

    function formatVin(rawValue) {
        return rawValue
            .toUpperCase()
            .replace(/[^A-HJ-NPR-Z0-9]/g, '')
            .slice(0, 17);
    }

    function formatAnio(rawValue) {
        return rawValue.replace(/\D/g, '').slice(0, 4);
    }

    function formatEntero(rawValue) {
        return rawValue.replace(/\D/g, '');
    }

    function formatMonto(rawValue) {
        let clean = rawValue.replace(',', '.').replace(/[^0-9.]/g, '');
        const firstDot = clean.indexOf('.');
        if (firstDot !== -1) {
            const intPart = clean.slice(0, firstDot);
            const decPart = clean.slice(firstDot + 1).replace(/\./g, '').slice(0, 2);
            clean = intPart + '.' + decPart;
        }
        return clean;
    }

    function setFieldValidity(input, message) {
        input.setCustomValidity(message || '');
        const feedback = input.parentElement && input.parentElement.querySelector('.invalid-feedback');
        if (feedback && message) {
            feedback.textContent = message;
        }
    }

    function validateField(input) {
        const fmt = input.dataset.format;
        const val = input.value.trim();
        let message = '';

        if (fmt === 'telefono-hn') {
            if (!val && input.required) {
                message = 'Ingresá un número de teléfono en formato +504 XXXX-XXXX.';
            } else if (val && !PATTERNS.telefonoHn.test(val)) {
                message = 'Formato inválido. Usá +504 seguido de 8 dígitos (ej. +504 9756-4515).';
            }
        } else if (fmt === 'placa-hn') {
            if (!val && input.required) {
                message = 'Ingresá la placa del vehículo (ej. HAA-1234).';
            } else if (val && !PATTERNS.placaHn.test(val)) {
                message = 'Formato inválido. Usá 3 letras y 4 números (ej. HAA-1234).';
            }
        } else if (fmt === 'vin') {
            if (val && !PATTERNS.vin.test(val)) {
                message = 'El VIN debe tener exactamente 17 caracteres alfanuméricos (sin I, O ni Q).';
            }
        } else if (fmt === 'anio') {
            if (val) {
                const num = Number(val);
                if (!/^\d{4}$/.test(val) || num < 1900 || num > 2100) {
                    message = 'Ingresá un año válido de 4 dígitos entre 1900 y 2100.';
                }
            }
        } else if (fmt === 'correo') {
            if (val && !PATTERNS.correo.test(val)) {
                message = 'Ingresá un correo electrónico válido (ej. cliente@correo.com).';
            }
        } else if (fmt === 'entero') {
            if (!val && input.required) {
                message = 'Este campo es obligatorio.';
            } else if (val) {
                const num = Number(val);
                const min = input.min !== '' ? Number(input.min) : null;
                const max = input.max !== '' ? Number(input.max) : null;
                if (!/^\d+$/.test(val)) {
                    message = 'Ingresá solo números enteros.';
                } else if (min !== null && num < min) {
                    message = `El valor mínimo permitido es ${min}.`;
                } else if (max !== null && num > max) {
                    message = `El valor máximo permitido es ${max}.`;
                }
            }
        } else if (fmt === 'monto') {
            if (!val && input.required) {
                message = 'Ingresá el monto del pago.';
            } else if (val) {
                const num = Number(val);
                const max = input.dataset.maxSaldo ? Number(input.dataset.maxSaldo) : null;
                if (!PATTERNS.monto.test(val) || Number.isNaN(num) || num <= 0) {
                    message = 'Ingresá un monto mayor que 0 con máximo 2 decimales.';
                } else if (max !== null && num > max) {
                    message = `El monto no puede superar el saldo pendiente (L ${max.toFixed(2)}).`;
                }
            }
        }

        // Validación adicional de stock para repuestos
        if (!message && input.dataset.stockSelect) {
            const select = document.querySelector(input.dataset.stockSelect);
            if (select && select.selectedOptions.length > 0) {
                const stockAttr = select.selectedOptions[0].dataset.stock;
                if (stockAttr !== undefined && stockAttr !== '') {
                    const stock = Number(stockAttr);
                    const qty = Number(val);
                    if (!Number.isNaN(stock) && qty > stock) {
                        message = `Stock insuficiente. Disponible: ${stock} unidad(es).`;
                    }
                }
            }
        }

        setFieldValidity(input, message);
        return input.checkValidity();
    }

    function updateVinCounter(input) {
        const counterSelector = input.dataset.vinCounter;
        if (!counterSelector) return;
        const counter = document.querySelector(counterSelector);
        if (counter) {
            counter.textContent = `${input.value.length}/17`;
        }
    }

    function updateVisualState(input) {
        const form = input.closest('form');
        const shouldShow = form && form.classList.contains('was-validated') || input.dataset.touched === 'true';
        if (!shouldShow) return;

        if (input.checkValidity()) {
            input.classList.remove('is-invalid');
            if (input.value.trim() !== '') {
                input.classList.add('is-valid');
            } else {
                input.classList.remove('is-valid');
            }
        } else {
            input.classList.remove('is-valid');
            input.classList.add('is-invalid');
        }
    }

    function bindFormattedInputs() {
        const inputs = document.querySelectorAll('[data-format]');

        inputs.forEach((input) => {
            const fmt = input.dataset.format;

            if (fmt === 'telefono-hn') {
                input.addEventListener('focus', () => {
                    if (input.value.trim() === '') {
                        input.value = '+504 ';
                    }
                });

                input.addEventListener('blur', () => {
                    if (input.value.trim() === '+504' || input.value.trim() === '+504 ') {
                        input.value = '';
                    }
                    input.dataset.touched = 'true';
                    validateField(input);
                    updateVisualState(input);
                });
            }

            if (fmt === 'correo') {
                input.addEventListener('blur', () => {
                    input.value = input.value.trim().toLowerCase();
                    input.dataset.touched = 'true';
                    validateField(input);
                    updateVisualState(input);
                });
            }

            input.addEventListener('input', () => {
                if (fmt === 'telefono-hn') {
                    // Permitir borrar todo si el usuario borra el prefijo
                    if (input.value === '+504' || input.value === '+50' || input.value === '+5' || input.value === '+') {
                        input.value = '';
                    } else {
                        input.value = formatTelefonoHn(input.value);
                    }
                } else if (fmt === 'placa-hn') {
                    input.value = formatPlacaHn(input.value);
                } else if (fmt === 'vin') {
                    input.value = formatVin(input.value);
                    updateVinCounter(input);
                } else if (fmt === 'anio') {
                    input.value = formatAnio(input.value);
                } else if (fmt === 'entero') {
                    input.value = formatEntero(input.value);
                } else if (fmt === 'monto') {
                    input.value = formatMonto(input.value);
                }

                validateField(input);
                updateVisualState(input);
            });

            if (fmt !== 'telefono-hn' && fmt !== 'correo') {
                input.addEventListener('blur', () => {
                    input.dataset.touched = 'true';
                    validateField(input);
                    updateVisualState(input);
                });
            }

            if (fmt === 'vin') {
                updateVinCounter(input);
            }
        });

        // Revalidar cantidad de repuesto al cambiar el repuesto seleccionado
        document.querySelectorAll('[data-stock-select]').forEach((qtyInput) => {
            const select = document.querySelector(qtyInput.dataset.stockSelect);
            if (select) {
                select.addEventListener('change', () => {
                    validateField(qtyInput);
                    updateVisualState(qtyInput);
                });
            }
        });
    }

    function bindForms() {
        document.querySelectorAll('form[data-gt-validate]').forEach((form) => {
            form.addEventListener('submit', (event) => {
                const formattedInputs = form.querySelectorAll('[data-format]');
                formattedInputs.forEach((input) => {
                    input.dataset.touched = 'true';
                    validateField(input);
                });

                if (!form.checkValidity()) {
                    event.preventDefault();
                    event.stopPropagation();

                    const firstInvalid = form.querySelector(':invalid');
                    if (firstInvalid) {
                        firstInvalid.focus();
                    }
                }

                form.classList.add('was-validated');
                formattedInputs.forEach(updateVisualState);
            });
        });
    }

    document.addEventListener('DOMContentLoaded', () => {
        bindFormattedInputs();
        bindForms();
    });
})();
