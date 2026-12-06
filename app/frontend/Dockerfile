FROM node:24-slim
WORKDIR /srv
COPY package.json package-lock.json ./
RUN npm ci
COPY index.html tsconfig.json vite.config.ts ./
COPY src src
CMD ["npm", "run", "dev", "--", "--host", "0.0.0.0"]
