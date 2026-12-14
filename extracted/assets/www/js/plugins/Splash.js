/*:
 * @plugindesc Kagura Games Splash Screen Plugin
 * @author Kagura Games
 *
 * @param SplashScreen
 * @text Splash Screens
 * 
 * @param m_images
 * @desc m_images to show
 * @parent SplashScreen
 * @text Images
 * @type file[]
 * @require 1
 * @dir img/system
 * 
 * @param SplashOptions
 * @text Splash Screen Options
 * @parent SplashScreen
 * 
 * @param m_fadeInTime
 * @desc Time taken to fade in
 * @text Fade In Time
 * @type number
 * @parent SplashOptions
 * @max 60
 * @min 0
 * @default 30
 *
 * @param m_displayTime
 * @text Display Time
 * @desc Time taken to display each image
 * @parent SplashOptions
 * @type number
 * @max 150
 * @min 0
 * @default 55
 * 
 * @param m_fadeOutTime
 * @text Fade Out Time
 * @desc Time taken to fade out
 * @type number
 * @parent SplashOptions
 * @max 40
 * @min 0
 * @default 20
 * 
 * @param Options
 * @text Game Launch Options
 * 
 * @param m_switchFullScreen
 * @parent Options
 * @text Switch controlling full screen mode
 * @type switch
 * @default 0
 *
 * @param m_switchHideSplash
 * @parent Options
 * @text Switch controlling if the splash screens are hidden
 * @type switch
 * @default 0
 *
 * @help This plugin does not provide plugin commands.
 */

/*jshint esversion: 6 */

var Kagura = Kagura || {}; // jshint ignore:line
Kagura.Splash = Kagura.Splash || {};

var Imported = Imported || {}; // jshint ignore:line
Imported["Kagura Splash"] = 1.00;

(($) => {
	"use strict";
	$.m_params = PluginManager.parameters('Splash');

	$.m_images = JSON.parse($.m_params.m_images);

	$.m_fadeInTime = Number($.m_params.m_fadeInTime) || 30;
	$.m_fadeOutTime = Number($.m_params.m_fadeOutTime) || 20;
	$.m_displayTime = Number($.m_params.m_displayTime) || 45;
	$.m_switchFullScreen = Number($.m_params.m_switchFullScreen) || 0;
	$.m_switchHideSplash = Number($.m_params.m_switchHideSplash) || 0;

	$.m_init = false;
	$.m_currentScreen = 0;

	function Splash_Screen() {
		this.initialize.apply(this, arguments);
	}

	Splash_Screen.prototype = Object.create(Scene_Base.prototype);
	Splash_Screen.prototype.constructor = Splash_Screen;


	Splash_Screen.prototype.initialize = function () {
		Scene_Base.prototype.initialize.call(this);
		this.fadeInDone = false;
		this.fadeOutDone = false;
		this.splashImg = null;
		this.waitTime = $.m_displayTime;
		this.done = false;
	};

	Splash_Screen.prototype.create = function () {
		Scene_Base.prototype.create.call(this);
		this.createSplashScreen();
	};

	Splash_Screen.prototype.start = function () {
		Scene_Base.prototype.start.call(this);
		SceneManager.clearStack();
	};

	Splash_Screen.prototype.update = function () {
		if (!this.fadeInDone) {
			this.splashImg.opacity = 255;
			this.startFadeIn($.m_fadeInTime, false);
			this.fadeInDone = true;
		}
		else {
			if (this.waitTime > 0 && !this.fadeOutDone)
				this.waitTime--;
			else {
				if (!this.fadeOutDone) {
					this.startFadeOut($.m_fadeOutTime, false);
					this.fadeOutDone = true;
				}
			}
		}

		if (Input.isTriggered('ok') || TouchInput.isTriggered()) {
			this.fadeOutDone = true;
		}

		if (this.fadeOutDone && !this.done) {
			this.done = true;
			this.showTitle();
		}

		Scene_Base.prototype.update.call(this);
	};

	Splash_Screen.prototype.createSplashScreen = function () {
		this.splashImg = new Sprite(ImageManager.loadSystem($.m_images[$.m_currentScreen]));
		this.splashImg.opacity = 0;
		this.centerSprite(this.splashImg);
		this.addChild(this.splashImg);
	};

	Splash_Screen.prototype.centerSprite = function (sprite) {
		sprite.x = Graphics.width / 2;
		sprite.y = Graphics.height / 2;
		sprite.anchor.x = 0.5;
		sprite.anchor.y = 0.5;
	};

	Splash_Screen.prototype.showTitle = function () {
		Scene_Base.prototype.start.call(this);

		$.m_currentScreen++;
		if ($.m_currentScreen < $.m_images.length)
			SceneManager.goto(Splash_Screen);
		else
			SceneManager.goto(Scene_Title);
	};

	$.SceneManager_goto_org = SceneManager.goto;
	SceneManager.goto = function (sceneClass) {
		if (sceneClass === Scene_Title && !$.m_init) {
			$.m_init = true;
			if ($gameSwitches.value($.m_switchFullScreen)) {
				Graphics._requestFullScreen();
			}
			if ($gameSwitches.value($.m_switchHideSplash)) {
				$.m_currentScreen = $.m_images.length;
				$.SceneManager_goto_org.call(this, sceneClass);
			} else {
				SceneManager.goto(Splash_Screen);
			}
		}
		else {
			$.SceneManager_goto_org.call(this, sceneClass);
		}
	};
})(Kagura.Splash);