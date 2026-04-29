// =============================================================================
// 文件: tailwind.config.js
// 描述: Tailwind CSS 配置
// =============================================================================
/** @type {import('tailwindcss').Config} */
export default {
  // content 指定 Tailwind 扫描的文件范围，用于 Tree-shaking 未使用的样式
  content: [
    './index.html',
    './src/**/*.{vue,js,ts,jsx,tsx}',
  ],
  theme: {
    extend: {
      // 自定义颜色主题（预留扩展位置）
      colors: {
        primary: {
          50:  '#f0fdf4',
          100: '#dcfce7',
          200: '#bbf7d0',
          300: '#86efac',
          400: '#4ade80',
          500: '#22c55e',
          600: '#16a34a',
          700: '#15803d',
          800: '#166534',
          900: '#14532d',
        },
      },
      fontFamily: {
        // 自定义字体（预留扩展位置）
        sans: ['Noto Sans SC', 'system-ui', 'sans-serif'],
      },
    },
  },
  plugins: [],
}
