# Stage 1: Build the React application
FROM node:20-slim AS builder

WORKDIR /app

# Install dependencies specifically
COPY package.json package-lock.json* ./
RUN npm install

# Copy application files and build
COPY . .
RUN npm run build

# Stage 2: Serve the production build using lightweight NGINX
FROM nginx:alpine

# Copy built assets from builder stage
COPY --from=builder /app/dist /usr/share/nginx/html

# Map port 80 
EXPOSE 80
CMD ["nginx", "-g", "daemon off;"]
