/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,jsx}'],
  theme: {
    extend: {
      colors: {
        krishi: { 50: '#f0f7f2', 100: '#dcebe0', 200: '#b9d7c2', 500: '#2f8f5b', 600: '#1f7a4a', 700: '#176139', 900: '#0f3d25' },
        amber: { 50: '#fff8e6', 500: '#c98a1b' },
      },
      fontFamily: { sans: ['"Noto Sans Kannada"', 'Inter', 'system-ui', 'sans-serif'] },
    },
  },
  plugins: [],
}
