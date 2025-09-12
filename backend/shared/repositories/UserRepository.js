const BaseRepository = require('./BaseRepository');
const { User, UserPreferences, Achievement, LearningPath } = require('../models');
const { Op } = require('sequelize');

class UserRepository extends BaseRepository {
  constructor() {
    super(User);
  }

  // User-specific methods
  async findByEmail(email, options = {}) {
    try {
      return await this.model.findOne({
        where: { email: email.toLowerCase() },
        include: [
          {
            model: UserPreferences,
            as: 'preferences'
          },
          {
            model: Achievement,
            as: 'achievements',
            where: { verificationStatus: 'verified' },
            required: false
          }
        ],
        ...options
      });
    } catch (error) {
      this.handleError('findByEmail', error);
    }
  }

  async createWithPreferences(userData, preferencesData = {}) {
    return await this.executeInTransaction(async (transaction) => {
      // Create user
      const user = await this.model.create(userData, { transaction });

      // Create default preferences
      const defaultPreferences = {
        userId: user.id,
        learningPreferences: {
          difficultyPreference: 'adaptive',
          contentPace: 'medium',
          gamificationLevel: 'high',
          collaborationPreference: 'moderate',
          ...preferencesData.learningPreferences
        },
        engagementMetrics: {
          attentionLevel: 0.5,
          completionRate: 0.0,
          interactionFrequency: 0.0,
          sessionDuration: 0,
          ...preferencesData.engagementMetrics
        },
        notificationSettings: {
          emailNotifications: true,
          pushNotifications: true,
          weeklyReports: true,
          achievementAlerts: true,
          ...preferencesData.notificationSettings
        },
        privacySettings: {
          profileVisibility: 'institution',
          shareAchievements: true,
          shareProgress: true,
          dataCollection: true,
          ...preferencesData.privacySettings
        }
      };

      await UserPreferences.create(defaultPreferences, { transaction });

      // Return user with preferences
      return await this.findById(user.id, {
        include: [
          { model: UserPreferences, as: 'preferences' }
        ]
      });
    });
  }

  async updatePreferences(userId, preferencesData) {
    try {
      const user = await this.findById(userId, {
        include: [{ model: UserPreferences, as: 'preferences' }]
      });

      if (!user) {
        throw new Error('User not found');
      }

      if (user.preferences) {
        await user.preferences.update(preferencesData);
      } else {
        await UserPreferences.create({
          userId,
          ...preferencesData
        });
      }

      return await this.findById(userId, {
        include: [{ model: UserPreferences, as: 'preferences' }]
      });
    } catch (error) {
      this.handleError('updatePreferences', error);
    }
  }

  async updateEngagementMetrics(userId, metrics) {
    try {
      const user = await this.findById(userId, {
        include: [{ model: UserPreferences, as: 'preferences' }]
      });

      if (!user || !user.preferences) {
        throw new Error('User or preferences not found');
      }

      const currentMetrics = user.preferences.engagementMetrics || {};
      const updatedMetrics = { ...currentMetrics, ...metrics };

      await user.preferences.update({
        engagementMetrics: updatedMetrics
      });

      return updatedMetrics;
    } catch (error) {
      this.handleError('updateEngagementMetrics', error);
    }
  }

  async getUserProgress(userId) {
    try {
      const user = await this.findById(userId, {
        include: [
          {
            model: Achievement,
            as: 'achievements',
            where: { verificationStatus: 'verified' },
            required: false
          },
          {
            model: LearningPath,
            as: 'learningPaths',
            required: false
          }
        ]
      });

      if (!user) {
        throw new Error('User not found');
      }

      // Calculate progress statistics
      const totalAchievements = user.achievements.length;
      const totalRewardPoints = user.achievements.reduce((sum, achievement) => 
        sum + (achievement.rewardPoints || 0), 0);
      const totalEcoCoins = user.achievements.reduce((sum, achievement) => 
        sum + (achievement.ecoCoins || 0), 0);

      const learningPaths = user.learningPaths || [];
      const completedPaths = learningPaths.filter(path => path.status === 'completed');
      const inProgressPaths = learningPaths.filter(path => path.status === 'in_progress');

      const totalTimeSpent = learningPaths.reduce((sum, path) => 
        sum + (path.timeSpent || 0), 0);

      return {
        userId: user.id,
        achievements: {
          total: totalAchievements,
          rewardPoints: totalRewardPoints,
          ecoCoins: totalEcoCoins,
          byType: this.groupAchievementsByType(user.achievements)
        },
        learning: {
          completedPaths: completedPaths.length,
          inProgressPaths: inProgressPaths.length,
          totalTimeSpent: totalTimeSpent,
          averageProgress: this.calculateAverageProgress(learningPaths)
        },
        environmentalImpact: await this.calculateEnvironmentalImpact(user.achievements)
      };
    } catch (error) {
      this.handleError('getUserProgress', error);
    }
  }

  async findByInstitution(institutionId, options = {}) {
    try {
      return await this.findAll({
        where: { institutionId },
        include: [
          {
            model: UserPreferences,
            as: 'preferences'
          }
        ],
        ...options
      });
    } catch (error) {
      this.handleError('findByInstitution', error);
    }
  }

  async findByRole(role, options = {}) {
    try {
      return await this.findAll({
        where: { role },
        ...options
      });
    } catch (error) {
      this.handleError('findByRole', error);
    }
  }

  async findActiveUsers(options = {}) {
    try {
      return await this.findAll({
        where: { 
          isActive: true,
          emailVerified: true
        },
        ...options
      });
    } catch (error) {
      this.handleError('findActiveUsers', error);
    }
  }

  async findRecentlyActive(days = 7, options = {}) {
    const cutoffDate = new Date();
    cutoffDate.setDate(cutoffDate.getDate() - days);

    try {
      return await this.findAll({
        where: {
          lastLogin: {
            [Op.gte]: cutoffDate
          },
          isActive: true
        },
        ...options
      });
    } catch (error) {
      this.handleError('findRecentlyActive', error);
    }
  }

  async searchUsers(searchTerm, options = {}) {
    try {
      return await this.search(searchTerm, ['name', 'email'], {
        where: {
          isActive: true,
          ...options.where
        },
        include: [
          {
            model: UserPreferences,
            as: 'preferences'
          }
        ],
        ...options
      });
    } catch (error) {
      this.handleError('searchUsers', error);
    }
  }

  async getUserStats() {
    try {
      const stats = await Promise.all([
        this.count({ isActive: true }),
        this.count({ role: 'student', isActive: true }),
        this.count({ role: 'educator', isActive: true }),
        this.count({ role: 'enterprise', isActive: true }),
        this.count({ 
          lastLogin: {
            [Op.gte]: new Date(Date.now() - 24 * 60 * 60 * 1000) // Last 24 hours
          }
        })
      ]);

      return {
        totalActiveUsers: stats[0],
        students: stats[1],
        educators: stats[2],
        enterprise: stats[3],
        activeToday: stats[4]
      };
    } catch (error) {
      this.handleError('getUserStats', error);
    }
  }

  // Helper methods
  groupAchievementsByType(achievements) {
    return achievements.reduce((groups, achievement) => {
      const type = achievement.achievementType;
      if (!groups[type]) {
        groups[type] = [];
      }
      groups[type].push(achievement);
      return groups;
    }, {});
  }

  calculateAverageProgress(learningPaths) {
    if (learningPaths.length === 0) return 0;
    
    const totalProgress = learningPaths.reduce((sum, path) => 
      sum + (path.progressPercentage || 0), 0);
    
    return totalProgress / learningPaths.length;
  }

  async calculateEnvironmentalImpact(achievements) {
    const impact = {
      carbonOffset: 0,
      treesPlanted: 0,
      wasteRecycled: 0,
      waterSaved: 0,
      energySaved: 0
    };

    achievements.forEach(achievement => {
      const achievementImpact = achievement.calculateEnvironmentalImpact();
      
      impact.carbonOffset += achievementImpact.carbonOffset || 0;
      
      if (achievement.achievementType === 'tree_planting') {
        impact.treesPlanted += achievement.environmentalImpact.treesPlanted || 0;
      } else if (achievement.achievementType === 'waste_segregation') {
        impact.wasteRecycled += achievement.environmentalImpact.wasteAmount || 0;
      } else if (achievement.achievementType === 'water_conservation') {
        impact.waterSaved += achievement.environmentalImpact.waterAmount || 0;
      } else if (achievement.achievementType === 'energy_saving') {
        impact.energySaved += achievement.environmentalImpact.energyAmount || 0;
      }
    });

    return impact;
  }

  async deactivateUser(userId, reason = '') {
    try {
      return await this.update(userId, {
        isActive: false,
        deactivatedAt: new Date(),
        deactivationReason: reason
      });
    } catch (error) {
      this.handleError('deactivateUser', error);
    }
  }

  async reactivateUser(userId) {
    try {
      return await this.update(userId, {
        isActive: true,
        deactivatedAt: null,
        deactivationReason: null
      });
    } catch (error) {
      this.handleError('reactivateUser', error);
    }
  }
}

module.exports = UserRepository;