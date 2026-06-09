import type { Config } from 'tailwindcss';

const config: Config = {
  content: [
    './app/**/*.{ts,tsx}',
    './components/**/*.{ts,tsx}',
    './lib/**/*.{ts,tsx}',
  ],
  theme: {
    extend: {
      fontFamily: {
        body: ['system-ui', 'sans-serif'],
        display: ['system-ui', 'sans-serif'],
      },
      colors: {
        mku: {
          blue: '#245B82',
          blueDark: '#1a4666',
          bg: '#F9FAFB',
          card: '#FFFFFF',
          text: '#1F2937',
          muted: '#4B5563',
          border: '#E5E7EB',
          gold: '#F2A900',
        },
      },
      boxShadow: {
        glow: '0 4px 6px -1px rgb(0 0 0 / 0.1), 0 2px 4px -2px rgb(0 0 0 / 0.1)',
      },
      backgroundImage: {
        'mku-radial': 'none',
      },
      borderRadius: {
        '4xl': '2rem',
      },
    },
  },
  plugins: [],
};

export default config;
