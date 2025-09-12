const redis = require('redis');
const logger = require('../utils/logger');

class RedisService {
  constructor() {
    this.client = null;
    this.isConnected = false;
  }

  // Connect to Redis
  async connect() {
    try {
      this.client = redis.createClient({
        host: process.env.REDIS_HOST || 'localhost',
        port: process.env.REDIS_PORT || 6379,
        password: process.env.REDIS_PASSWORD,
        db: process.env.REDIS_DB || 0,
        retryDelayOnFailover: 100,
        enableReadyCheck: true,
        maxRetriesPerRequest: 3,
      });

      this.client.on('error', (error) => {
        logger.error('Redis connection error:', error);
        this.isConnected = false;
      });

      this.client.on('connect', () => {
        logger.info('✅ Redis connected successfully');
        this.isConnected = true;
      });

      this.client.on('ready', () => {
        logger.info('✅ Redis ready for operations');
      });

      this.client.on('end', () => {
        logger.info('Redis connection ended');
        this.isConnected = false;
      });

      await this.client.connect();
      return this.client;
    } catch (error) {
      logger.error('Failed to connect to Redis:', error);
      throw error;
    }
  }

  // Check if Redis is connected
  isRedisConnected() {
    return this.isConnected && this.client && this.client.isReady;
  }

  // User session management
  async setUserSession(userId, token, ttl = 7 * 24 * 60 * 60) { // 7 days default
    try {
      const key = `session:${userId}:${token}`;
      await this.client.setEx(key, ttl, JSON.stringify({
        userId,
        token,
        createdAt: new Date().toISOString()
      }));
      
      // Also maintain a set of all user sessions for easy invalidation
      await this.client.sAdd(`user_sessions:${userId}`, token);
      await this.client.expire(`user_sessions:${userId}`, ttl);
      
      return true;
    } catch (error) {
      logger.error('Error setting user session:', error);
      return false;
    }
  }

  async checkUserSession(userId, token) {
    try {
      const key = `session:${userId}:${token}`;
      const session = await this.client.get(key);
      return session !== null;
    } catch (error) {
      logger.error('Error checking user session:', error);
      return false;
    }
  }

  async deleteUserSession(userId, token) {
    try {
      const key = `session:${userId}:${token}`;
      await this.client.del(key);
      await this.client.sRem(`user_sessions:${userId}`, token);
      return true;
    } catch (error) {
      logger.error('Error deleting user session:', error);
      return false;
    }
  }

  async invalidateUserSessions(userId) {
    try {
      // Get all user sessions
      const tokens = await this.client.sMembers(`user_sessions:${userId}`);
      
      // Delete all session keys
      const deletePromises = tokens.map(token => 
        this.client.del(`session:${userId}:${token}`)
      );
      
      await Promise.all(deletePromises);
      
      // Delete the user sessions set
      await this.client.del(`user_sessions:${userId}`);
      
      return true;
    } catch (error) {
      logger.error('Error invalidating user sessions:', error);
      return false;
    }
  }

  // Email verification tokens
  async setEmailVerificationToken(userId, token, ttl = 24 * 60 * 60) { // 24 hours
    try {
      const key = `email_verification:${token}`;
      await this.client.setEx(key, ttl, userId);
      return true;
    } catch (error) {
      logger.error('Error setting email verification token:', error);
      return false;
    }
  }

  async getEmailVerificationToken(token) {
    try {
      const key = `email_verification:${token}`;
      return await this.client.get(key);
    } catch (error) {
      logger.error('Error getting email verification token:', error);
      return null;
    }
  }

  async deleteEmailVerificationToken(token) {
    try {
      const key = `email_verification:${token}`;
      await this.client.del(key);
      return true;
    } catch (error) {
      logger.error('Error deleting email verification token:', error);
      return false;
    }
  }

  // Password reset tokens
  async setPasswordResetToken(userId, token, ttl = 60 * 60) { // 1 hour
    try {
      const key = `password_reset:${token}`;
      await this.client.setEx(key, ttl, userId);
      return true;
    } catch (error) {
      logger.error('Error setting password reset token:', error);
      return false;
    }
  }

  async getPasswordResetToken(token) {
    try {
      const key = `password_reset:${token}`;
      return await this.client.get(key);
    } catch (error) {
      logger.error('Error getting password reset token:', error);
      return null;
    }
  }

  async deletePasswordResetToken(token) {
    try {
      const key = `password_reset:${token}`;
      await this.client.del(key);
      return true;
    } catch (error) {
      logger.error('Error deleting password reset token:', error);
      return false;
    }
  }

  // Two-factor authentication
  async setTempTwoFactorSecret(userId, secret, ttl = 10 * 60) { // 10 minutes
    try {
      const key = `temp_2fa:${userId}`;
      await this.client.setEx(key, ttl, secret);
      return true;
    } catch (error) {
      logger.error('Error setting temp 2FA secret:', error);
      return false;
    }
  }

  async getTempTwoFactorSecret(userId) {
    try {
      const key = `temp_2fa:${userId}`;
      return await this.client.get(key);
    } catch (error) {
      logger.error('Error getting temp 2FA secret:', error);
      return null;
    }
  }

  async deleteTempTwoFactorSecret(userId) {
    try {
      const key = `temp_2fa:${userId}`;
      await this.client.del(key);
      return true;
    } catch (error) {
      logger.error('Error deleting temp 2FA secret:', error);
      return false;
    }
  }

  // Rate limiting
  async incrementRateLimit(key, windowMs, maxRequests) {
    try {
      const current = await this.client.incr(key);
      
      if (current === 1) {
        await this.client.expire(key, Math.ceil(windowMs / 1000));
      }
      
      return {
        current,
        remaining: Math.max(0, maxRequests - current),
        resetTime: await this.client.ttl(key)
      };
    } catch (error) {
      logger.error('Error incrementing rate limit:', error);
      return { current: 0, remaining: maxRequests, resetTime: 0 };
    }
  }

  // Cache management
  async set(key, value, ttl = 3600) {
    try {
      const serializedValue = JSON.stringify(value);
      if (ttl) {
        await this.client.setEx(key, ttl, serializedValue);
      } else {
        await this.client.set(key, serializedValue);
      }
      return true;
    } catch (error) {
      logger.error('Error setting cache:', error);
      return false;
    }
  }

  async get(key) {
    try {
      const value = await this.client.get(key);
      return value ? JSON.parse(value) : null;
    } catch (error) {
      logger.error('Error getting cache:', error);
      return null;
    }
  }

  async del(key) {
    try {
      await this.client.del(key);
      return true;
    } catch (error) {
      logger.error('Error deleting cache:', error);
      return false;
    }
  }

  async exists(key) {
    try {
      return await this.client.exists(key);
    } catch (error) {
      logger.error('Error checking cache existence:', error);
      return false;
    }
  }

  // Hash operations for complex data
  async hSet(key, field, value, ttl = null) {
    try {
      await this.client.hSet(key, field, JSON.stringify(value));
      if (ttl) {
        await this.client.expire(key, ttl);
      }
      return true;
    } catch (error) {
      logger.error('Error setting hash field:', error);
      return false;
    }
  }

  async hGet(key, field) {
    try {
      const value = await this.client.hGet(key, field);
      return value ? JSON.parse(value) : null;
    } catch (error) {
      logger.error('Error getting hash field:', error);
      return null;
    }
  }

  async hGetAll(key) {
    try {
      const hash = await this.client.hGetAll(key);
      const result = {};
      
      for (const [field, value] of Object.entries(hash)) {
        try {
          result[field] = JSON.parse(value);
        } catch {
          result[field] = value;
        }
      }
      
      return result;
    } catch (error) {
      logger.error('Error getting hash:', error);
      return {};
    }
  }

  // List operations
  async lPush(key, value, ttl = null) {
    try {
      await this.client.lPush(key, JSON.stringify(value));
      if (ttl) {
        await this.client.expire(key, ttl);
      }
      return true;
    } catch (error) {
      logger.error('Error pushing to list:', error);
      return false;
    }
  }

  async lRange(key, start = 0, end = -1) {
    try {
      const values = await this.client.lRange(key, start, end);
      return values.map(value => {
        try {
          return JSON.parse(value);
        } catch {
          return value;
        }
      });
    } catch (error) {
      logger.error('Error getting list range:', error);
      return [];
    }
  }

  // Set operations
  async sAdd(key, value, ttl = null) {
    try {
      await this.client.sAdd(key, JSON.stringify(value));
      if (ttl) {
        await this.client.expire(key, ttl);
      }
      return true;
    } catch (error) {
      logger.error('Error adding to set:', error);
      return false;
    }
  }

  async sMembers(key) {
    try {
      const values = await this.client.sMembers(key);
      return values.map(value => {
        try {
          return JSON.parse(value);
        } catch {
          return value;
        }
      });
    } catch (error) {
      logger.error('Error getting set members:', error);
      return [];
    }
  }

  // Cleanup and maintenance
  async flushUserData(userId) {
    try {
      const pattern = `*:${userId}:*`;
      const keys = await this.client.keys(pattern);
      
      if (keys.length > 0) {
        await this.client.del(keys);
      }
      
      return true;
    } catch (error) {
      logger.error('Error flushing user data:', error);
      return false;
    }
  }

  async getStats() {
    try {
      const info = await this.client.info();
      const dbSize = await this.client.dbSize();
      
      return {
        connected: this.isConnected,
        dbSize,
        info: info.split('\r\n').reduce((acc, line) => {
          const [key, value] = line.split(':');
          if (key && value) {
            acc[key] = value;
          }
          return acc;
        }, {})
      };
    } catch (error) {
      logger.error('Error getting Redis stats:', error);
      return { connected: false, error: error.message };
    }
  }

  // Graceful shutdown
  async disconnect() {
    try {
      if (this.client) {
        await this.client.quit();
        this.isConnected = false;
        logger.info('Redis connection closed gracefully');
      }
    } catch (error) {
      logger.error('Error disconnecting from Redis:', error);
    }
  }
}

module.exports = RedisService;