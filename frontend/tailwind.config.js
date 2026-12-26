/** @type {import('tailwindcss').Config} */
export default {
  darkMode: 'class',
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  theme: {
    extend: {
      colors: {
        brand: {
          primary: '#0F766E',
          secondary: '#164E63',
          surface: '#F5F8FA',
        },
        aqi: {
          good: '#16A34A',
          satisfactory: '#84CC16',
          moderate: '#EAB308',
          poor: '#F97316',
          verypoor: '#DC2626',
          severe: '#7F1D1D',
        },
      },
      fontFamily: {
        sans: ['Inter', 'DM Sans', 'system-ui', 'sans-serif'],
        display: ['Plus Jakarta Sans', 'Manrope', 'Inter', 'sans-serif'],
      },
      boxShadow: {
        card: '0 1px 3px rgba(15, 23, 42, 0.04), 0 8px 24px -12px rgba(15, 23, 42, 0.08)',
        elevated: '0 12px 32px -12px rgba(15, 118, 110, 0.14)',
      },
    },
  },
  plugins: [],
};
