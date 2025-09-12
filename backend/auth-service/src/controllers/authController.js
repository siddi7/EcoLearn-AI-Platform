const bcrypt = require('bcryptjs');
const jwt = require('jsonwebtoken');
const crypto = require('crypto');
const speakeasy = require('speakeasy');
const QRCode = require('qrcode');

const { User, UserPreferences } = require('../../../shared/models');
const UserRepository = require('../../../shared/repositories/UserRepository');
const { userSchemas, validate } = require('../../../shared/utils/validation');
const EmailService = require('../services/emailService');
const RedisService = require('../services/redisService');
const logger = require('../utils/logger');

class AuthController {
  constructor() {
    this.userRepository = new UserRepository();
    this.emailService = new EmailService();
    this.redisService = new RedisService();
  }

  // User registration
  async register(req, res, next) {
    try {
      const { email, password, name, role, institutionId, ...otherData } = req.body;

      // Check if user already exists
      const existingUser = await this.userRepository.findByEmail(email);
      if (existingUser) {
        return res.status(409).json({
          success: false,
          message: 'User with this email already exists'
        });
      }

      // Hash password
      const saltRounds = 12;
      const passwordHash = await bcrypt.hash(password, saltRounds);

      // Create user with preferences
      const userData = {
        email: email.toLowerCase(),
        passwordHash,
        name,
        role: role || 'student',
        institutionId,
        ...otherData
      };

      const user = await this.userRepository.createWithPreferences(userData);

      // Generate email verification token
      const verificationToken = crypto.randomBytes(32).toString('hex');
      await this.redisService.setEmailVerificationToken(user.id, verificationToken);

      // Send verification email
      await this.emailService.sendVerificationEmail(user.email, user.name, verificationToken);

      // Generate JWT token
      const token = this.generateToken(user);

      logger.info(`User registered successfully: ${user.email}`);

      res.status(201).json({
        success: true,
        message: 'User registered successfully. Please check your email for verification.',
        data: {
          user: {
            id: user.id,
            email: user.email,
            name: user.name,
            role: user.role,
            emailVerified: user.emailVerified
          },
          token
        }
      });

    } catch (error) {
      logger.error('Registration error:', error);
      next(error);
    }
  }

  // User login
  async login(req, res, next) {
    try {
      const { email, password, rememberMe = false } = req.body;

      // Find user by email
      const user = await this.userRepository.findByEmail(email);
      if (!user) {
        return res.status(401).json({
          success: false,
          message: 'Invalid email or password'
        });
      }

      // Check if user is active
      if (!user.isActive) {
        return res.status(403).json({
          success: false,
          message: 'Account is deactivated. Please contact support.'
        });
      }

      // Verify password
      const isPasswordValid = await bcrypt.compare(password, user.passwordHash);
      if (!isPasswordValid) {
        return res.status(401).json({
          success: false,
          message: 'Invalid email or password'
        });
      }

      // Check for 2FA
      if (user.twoFactorEnabled) {
        const tempToken = this.generateTempToken(user.id);
        return res.status(200).json({
          success: true,
          message: '2FA required',
          requiresTwoFactor: true,
          tempToken
        });
      }

      // Update last login
      await user.updateLastLogin();

      // Generate JWT token
      const tokenExpiry = rememberMe ? '30d' : '7d';
      const token = this.generateToken(user, tokenExpiry);

      // Store session in Redis
      await this.redisService.setUserSession(user.id, token, rememberMe ? 30 * 24 * 60 * 60 : 7 * 24 * 60 * 60);

      logger.info(`User logged in successfully: ${user.email}`);

      res.status(200).json({
        success: true,
        message: 'Login successful',
        data: {
          user: {
            id: user.id,
            email: user.email,
            name: user.name,
            role: user.role,
            emailVerified: user.emailVerified,
            profilePictureUrl: user.profilePictureUrl,
            preferences: user.preferences
          },
          token
        }
      });

    } catch (error) {
      logger.error('Login error:', error);
      next(error);
    }
  }

  // Two-factor authentication verification
  async verifyTwoFactor(req, res, next) {
    try {
      const { tempToken, code } = req.body;

      // Verify temp token
      const decoded = jwt.verify(tempToken, process.env.JWT_SECRET);
      const user = await this.userRepository.findById(decoded.userId);

      if (!user || !user.twoFactorSecret) {
        return res.status(401).json({
          success: false,
          message: 'Invalid token or 2FA not set up'
        });
      }

      // Verify 2FA code
      const verified = speakeasy.totp.verify({
        secret: user.twoFactorSecret,
        encoding: 'base32',
        token: code,
        window: 2
      });

      if (!verified) {
        return res.status(401).json({
          success: false,
          message: 'Invalid 2FA code'
        });
      }

      // Update last login
      await user.updateLastLogin();

      // Generate JWT token
      const token = this.generateToken(user);

      // Store session in Redis
      await this.redisService.setUserSession(user.id, token);

      logger.info(`2FA verification successful: ${user.email}`);

      res.status(200).json({
        success: true,
        message: '2FA verification successful',
        data: {
          user: {
            id: user.id,
            email: user.email,
            name: user.name,
            role: user.role,
            emailVerified: user.emailVerified,
            profilePictureUrl: user.profilePictureUrl
          },
          token
        }
      });

    } catch (error) {
      logger.error('2FA verification error:', error);
      next(error);
    }
  }

  // Setup two-factor authentication
  async setupTwoFactor(req, res, next) {
    try {
      const userId = req.user.id;
      const user = await this.userRepository.findById(userId);

      if (!user) {
        return res.status(404).json({
          success: false,
          message: 'User not found'
        });
      }

      // Generate secret
      const secret = speakeasy.generateSecret({
        name: `EcoLearn AI (${user.email})`,
        issuer: 'EcoLearn AI'
      });

      // Generate QR code
      const qrCodeUrl = await QRCode.toDataURL(secret.otpauth_url);

      // Store secret temporarily (not activated until verified)
      await this.redisService.setTempTwoFactorSecret(userId, secret.base32);

      res.status(200).json({
        success: true,
        message: '2FA setup initiated',
        data: {
          secret: secret.base32,
          qrCode: qrCodeUrl,
          manualEntryKey: secret.base32
        }
      });

    } catch (error) {
      logger.error('2FA setup error:', error);
      next(error);
    }
  }

  // Confirm two-factor authentication setup
  async confirmTwoFactor(req, res, next) {
    try {
      const { code } = req.body;
      const userId = req.user.id;

      // Get temporary secret
      const secret = await this.redisService.getTempTwoFactorSecret(userId);
      if (!secret) {
        return res.status(400).json({
          success: false,
          message: '2FA setup not initiated or expired'
        });
      }

      // Verify code
      const verified = speakeasy.totp.verify({
        secret,
        encoding: 'base32',
        token: code,
        window: 2
      });

      if (!verified) {
        return res.status(401).json({
          success: false,
          message: 'Invalid 2FA code'
        });
      }

      // Save secret to user and enable 2FA
      await this.userRepository.update(userId, {
        twoFactorSecret: secret,
        twoFactorEnabled: true
      });

      // Remove temporary secret
      await this.redisService.deleteTempTwoFactorSecret(userId);

      logger.info(`2FA enabled for user: ${req.user.email}`);

      res.status(200).json({
        success: true,
        message: '2FA enabled successfully'
      });

    } catch (error) {
      logger.error('2FA confirmation error:', error);
      next(error);
    }
  }

  // Disable two-factor authentication
  async disableTwoFactor(req, res, next) {
    try {
      const { password, code } = req.body;
      const userId = req.user.id;

      const user = await this.userRepository.findById(userId);
      if (!user) {
        return res.status(404).json({
          success: false,
          message: 'User not found'
        });
      }

      // Verify password
      const isPasswordValid = await bcrypt.compare(password, user.passwordHash);
      if (!isPasswordValid) {
        return res.status(401).json({
          success: false,
          message: 'Invalid password'
        });
      }

      // Verify 2FA code
      const verified = speakeasy.totp.verify({
        secret: user.twoFactorSecret,
        encoding: 'base32',
        token: code,
        window: 2
      });

      if (!verified) {
        return res.status(401).json({
          success: false,
          message: 'Invalid 2FA code'
        });
      }

      // Disable 2FA
      await this.userRepository.update(userId, {
        twoFactorSecret: null,
        twoFactorEnabled: false
      });

      logger.info(`2FA disabled for user: ${user.email}`);

      res.status(200).json({
        success: true,
        message: '2FA disabled successfully'
      });

    } catch (error) {
      logger.error('2FA disable error:', error);
      next(error);
    }
  }

  // Email verification
  async verifyEmail(req, res, next) {
    try {
      const { token } = req.params;

      // Get user ID from token
      const userId = await this.redisService.getEmailVerificationToken(token);
      if (!userId) {
        return res.status(400).json({
          success: false,
          message: 'Invalid or expired verification token'
        });
      }

      // Update user email verification status
      await this.userRepository.update(userId, { emailVerified: true });

      // Remove verification token
      await this.redisService.deleteEmailVerificationToken(token);

      logger.info(`Email verified for user ID: ${userId}`);

      res.status(200).json({
        success: true,
        message: 'Email verified successfully'
      });

    } catch (error) {
      logger.error('Email verification error:', error);
      next(error);
    }
  }

  // Resend verification email
  async resendVerification(req, res, next) {
    try {
      const { email } = req.body;

      const user = await this.userRepository.findByEmail(email);
      if (!user) {
        return res.status(404).json({
          success: false,
          message: 'User not found'
        });
      }

      if (user.emailVerified) {
        return res.status(400).json({
          success: false,
          message: 'Email is already verified'
        });
      }

      // Generate new verification token
      const verificationToken = crypto.randomBytes(32).toString('hex');
      await this.redisService.setEmailVerificationToken(user.id, verificationToken);

      // Send verification email
      await this.emailService.sendVerificationEmail(user.email, user.name, verificationToken);

      res.status(200).json({
        success: true,
        message: 'Verification email sent successfully'
      });

    } catch (error) {
      logger.error('Resend verification error:', error);
      next(error);
    }
  }

  // Forgot password
  async forgotPassword(req, res, next) {
    try {
      const { email } = req.body;

      const user = await this.userRepository.findByEmail(email);
      if (!user) {
        // Don't reveal if email exists or not
        return res.status(200).json({
          success: true,
          message: 'If the email exists, a password reset link has been sent'
        });
      }

      // Generate reset token
      const resetToken = crypto.randomBytes(32).toString('hex');
      await this.redisService.setPasswordResetToken(user.id, resetToken);

      // Send reset email
      await this.emailService.sendPasswordResetEmail(user.email, user.name, resetToken);

      logger.info(`Password reset requested for: ${user.email}`);

      res.status(200).json({
        success: true,
        message: 'If the email exists, a password reset link has been sent'
      });

    } catch (error) {
      logger.error('Forgot password error:', error);
      next(error);
    }
  }

  // Reset password
  async resetPassword(req, res, next) {
    try {
      const { token, newPassword } = req.body;

      // Get user ID from token
      const userId = await this.redisService.getPasswordResetToken(token);
      if (!userId) {
        return res.status(400).json({
          success: false,
          message: 'Invalid or expired reset token'
        });
      }

      // Hash new password
      const saltRounds = 12;
      const passwordHash = await bcrypt.hash(newPassword, saltRounds);

      // Update user password
      await this.userRepository.update(userId, { passwordHash });

      // Remove reset token
      await this.redisService.deletePasswordResetToken(token);

      // Invalidate all user sessions
      await this.redisService.invalidateUserSessions(userId);

      logger.info(`Password reset successful for user ID: ${userId}`);

      res.status(200).json({
        success: true,
        message: 'Password reset successfully'
      });

    } catch (error) {
      logger.error('Reset password error:', error);
      next(error);
    }
  }

  // Change password
  async changePassword(req, res, next) {
    try {
      const { currentPassword, newPassword } = req.body;
      const userId = req.user.id;

      const user = await this.userRepository.findById(userId);
      if (!user) {
        return res.status(404).json({
          success: false,
          message: 'User not found'
        });
      }

      // Verify current password
      const isCurrentPasswordValid = await bcrypt.compare(currentPassword, user.passwordHash);
      if (!isCurrentPasswordValid) {
        return res.status(401).json({
          success: false,
          message: 'Current password is incorrect'
        });
      }

      // Hash new password
      const saltRounds = 12;
      const passwordHash = await bcrypt.hash(newPassword, saltRounds);

      // Update password
      await this.userRepository.update(userId, { passwordHash });

      logger.info(`Password changed for user: ${user.email}`);

      res.status(200).json({
        success: true,
        message: 'Password changed successfully'
      });

    } catch (error) {
      logger.error('Change password error:', error);
      next(error);
    }
  }

  // Logout
  async logout(req, res, next) {
    try {
      const userId = req.user.id;
      const token = req.token;

      // Remove session from Redis
      await this.redisService.deleteUserSession(userId, token);

      logger.info(`User logged out: ${req.user.email}`);

      res.status(200).json({
        success: true,
        message: 'Logged out successfully'
      });

    } catch (error) {
      logger.error('Logout error:', error);
      next(error);
    }
  }

  // Logout from all devices
  async logoutAll(req, res, next) {
    try {
      const userId = req.user.id;

      // Invalidate all user sessions
      await this.redisService.invalidateUserSessions(userId);

      logger.info(`User logged out from all devices: ${req.user.email}`);

      res.status(200).json({
        success: true,
        message: 'Logged out from all devices successfully'
      });

    } catch (error) {
      logger.error('Logout all error:', error);
      next(error);
    }
  }

  // Get current user profile
  async getProfile(req, res, next) {
    try {
      const userId = req.user.id;

      const user = await this.userRepository.findById(userId, {
        include: [
          { model: UserPreferences, as: 'preferences' }
        ]
      });

      if (!user) {
        return res.status(404).json({
          success: false,
          message: 'User not found'
        });
      }

      res.status(200).json({
        success: true,
        data: {
          user: {
            id: user.id,
            email: user.email,
            name: user.name,
            role: user.role,
            institutionId: user.institutionId,
            profilePictureUrl: user.profilePictureUrl,
            dateOfBirth: user.dateOfBirth,
            phone: user.phone,
            address: user.address,
            city: user.city,
            state: user.state,
            preferredLanguage: user.preferredLanguage,
            learningStyle: user.learningStyle,
            emailVerified: user.emailVerified,
            twoFactorEnabled: user.twoFactorEnabled,
            lastLogin: user.lastLogin,
            createdAt: user.createdAt,
            preferences: user.preferences
          }
        }
      });

    } catch (error) {
      logger.error('Get profile error:', error);
      next(error);
    }
  }

  // Helper methods
  generateToken(user, expiresIn = '7d') {
    return jwt.sign(
      {
        userId: user.id,
        email: user.email,
        role: user.role
      },
      process.env.JWT_SECRET,
      { expiresIn }
    );
  }

  generateTempToken(userId) {
    return jwt.sign(
      { userId, temp: true },
      process.env.JWT_SECRET,
      { expiresIn: '10m' }
    );
  }
}

module.exports = new AuthController();