// Global MEASI IT Alumni Portal Frontend Logic

document.addEventListener('DOMContentLoaded', () => {
    const loader = document.getElementById('loader');
    
    // Page Loader Utilities
    window.showLoader = () => {
        if (loader) {
            loader.classList.remove('opacity-0', 'pointer-events-none');
            loader.classList.add('opacity-100', 'pointer-events-auto');
        }
    };
    
    window.hideLoader = () => {
        if (loader) {
            loader.classList.add('opacity-0', 'pointer-events-none');
            loader.classList.remove('opacity-100', 'pointer-events-auto');
        }
    };
    
    // Auto-show loader on form submissions that require full page reloads
    const forms = document.querySelectorAll('form:not([data-async])');
    forms.forEach(form => {
        form.addEventListener('submit', () => {
            window.showLoader();
        });
    });

    // Handle AJAX errors globally
    window.addEventListener('unhandledrejection', (event) => {
        console.error('Unhandled Promise Rejection:', event.reason);
        window.dispatchEvent(new CustomEvent('flash', {
            detail: { message: 'An unexpected connection error occurred.', category: 'error' }
        }));
    });
});
