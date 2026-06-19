// Scroll Reveals & Stats Counters Animations

document.addEventListener('DOMContentLoaded', () => {
    
    // 1. Scroll Reveal Observer
    const revealElements = document.querySelectorAll('.scroll-reveal');
    
    // Apply hidden states initially
    revealElements.forEach(el => {
        el.classList.add('reveal-hidden');
    });
    
    const revealObserver = new IntersectionObserver((entries, observer) => {
        entries.forEach(entry => {
            if (entry.isIntersecting) {
                entry.target.classList.add('reveal-visible');
                observer.unobserve(entry.target); // Trigger only once
            }
        });
    }, {
        threshold: 0.15,
        rootMargin: '0px 0px -50px 0px'
    });
    
    revealElements.forEach(el => {
        revealObserver.observe(el);
    });
    
    
    // 2. Animated Numeric Statistics Counters
    const counters = document.querySelectorAll('.counter-stat');
    
    const countUp = (element) => {
        const target = parseInt(element.getAttribute('data-target'), 10) || 0;
        const duration = 1500; // Total count animation duration in ms
        const frameRate = 1000 / 60; // 60 frames per second
        const totalFrames = Math.round(duration / frameRate);
        
        let frame = 0;
        
        const timer = setInterval(() => {
            frame++;
            // Ease out cubic function for smooth deceleration
            const progress = frame / totalFrames;
            const easeProgress = 1 - Math.pow(1 - progress, 3);
            const currentCount = Math.round(easeProgress * target);
            
            element.textContent = currentCount;
            
            if (frame >= totalFrames) {
                element.textContent = target; // Ensure exact final value is set
                clearInterval(timer);
            }
        }, frameRate);
    };
    
    const counterObserver = new IntersectionObserver((entries, observer) => {
        entries.forEach(entry => {
            if (entry.isIntersecting) {
                countUp(entry.target);
                observer.unobserve(entry.target); // Animate only once
            }
        });
    }, {
        threshold: 0.5
    });
    
    counters.forEach(counter => {
        counterObserver.observe(counter);
    });
    
});
