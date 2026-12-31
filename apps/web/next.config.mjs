/** @type {import('next').NextConfig} */
const nextConfig = {
  headers: async () => [
    {
      source: "/connect",
      headers: [
        { key: "Content-Security-Policy", value: "frame-ancestors 'none'" },
        { key: "Referrer-Policy", value: "no-referrer" },
      ],
    },
  ],
};

export default nextConfig;
