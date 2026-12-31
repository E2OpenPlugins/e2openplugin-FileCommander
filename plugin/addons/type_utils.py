#!/usr/bin/env python
# -*- coding: iso-8859-1 -*-

# Components
from __future__ import print_function
from Components.config import config, getConfigListEntry
from Components.Label import Label
from Components.ActionMap import ActionMap, HelpableActionMap
from Components.MenuList import MenuList
from Components.MovieList import IMAGE_EXTENSIONS
from Components.AVSwitch import AVSwitch
from Components.Pixmap import Pixmap
from Components.Sources.StaticText import StaticText
from Components.ConfigList import ConfigListScreen

# Screens
from Screens.Screen import Screen
from Screens.MessageBox import MessageBox
from Screens.HelpMenu import HelpableScreen
from Screens.InfoBar import MoviePlayer as Movie_Audio_Player
from Screens.ChoiceBox import ChoiceBox
from Screens.VirtualKeyBoard import VirtualKeyBoard

# Tools
from Tools.Directories import fileExists
from Tools.BoundFunction import boundFunction

# Various
from Plugins.Extensions.FileCommander.InputBox import InputBoxWide
from enigma import eTimer, ePicLoad, ePoint, eSize

from Tools.TextBoundary import getTextBoundarySize

import skin

from shutil import copyfile
from struct import error as struct_error, unpack
import os

# for locale (gettext)
from . import _

##################################

pname = _("File Commander - Addon Mediaplayer")
pdesc = _("play/show Files")
pversion = "1.0-r0"

# ### play with movieplayer ###


class MoviePlayer(Movie_Audio_Player):
	def __init__(self, session, service):
		self.session = session
		self.WithoutStopClose = False
		Movie_Audio_Player.__init__(self, self.session, service)

	def leavePlayer(self):
		self.is_closing = True
		self.session.openWithCallback(self.leavePlayerConfirmed, MessageBox, _("Exit movie player?"))

	def leavePlayerConfirmed(self, answer):
		if answer:
			self.close()

	def doEofInternal(self, playing):
		if not self.execing:
			return
		if not playing:
			return
		self.close()

	def showMovies(self):
		self.WithoutStopClose = True
		self.close()

	def movieSelected(self, service):
		self.leavePlayer(self.de_instance)

	def __onClose(self):
		if not(self.WithoutStopClose):
			self.session.nav.playService(self.lastservice)

# ### File viewer/line editor ###


class vEditor(Screen, HelpableScreen):

	skin = """
		<screen position="40,80" size="1200,600" resolution="1280,720" title="">
			<widget name="list_head" position="10,10" size="1170,45" font="Regular;20" foregroundColor="#00fff000"/>
			<widget name="filedata"  scrollbarMode="showOnDemand" position="10,60" size="1160,494" itemHeight="26"/>
			<widget source="key_red" render="Label" position="100,570" size="260,25" transparent="1" font="Regular;20"/>
			<widget source="key_green" render="Label" position="395,570" size="260,25"  transparent="1" font="Regular;20"/>
			<widget source="key_yellow" render="Label" position="690,570" size="260,25" transparent="1" font="Regular;20"/>
			<widget source="key_blue" render="Label" position="985,570" size="205,25" transparent="1" font="Regular;20"/>
			<ePixmap position="70,572" size="20,20" zPosition="1" pixmap="/usr/lib/enigma2/python/Plugins/Extensions/FileCommander/pic/button_red.png" scale="1" transparent="1" alphatest="blend"/>
			<ePixmap position="365,572" size="20,20" zPosition="1" pixmap="/usr/lib/enigma2/python/Plugins/Extensions/FileCommander/pic/button_green.png" scale="1" transparent="1" alphatest="blend"/>
			<ePixmap position="660,572" size="20,20" zPosition="1" pixmap="/usr/lib/enigma2/python/Plugins/Extensions/FileCommander/pic/button_yellow.png" scale="1" transparent="1" alphatest="blend"/>
			<ePixmap position="955,572" size="20,20" zPosition="1" pixmap="/usr/lib/enigma2/python/Plugins/Extensions/FileCommander/pic/button_blue.png" scale="1" transparent="1" alphatest="blend"/>
			### do not remove this line. Set x-size and font same as is set "input" in InputBoxWide screen ###
			<widget name="InputBoxWide_input" position="0,0" size="1080,0" font="Regular;22"/>
			###
		</screen>"""

	def __init__(self, session, file):
		pname = _("File Commander - Addon File-Viewer")
		self.skin = vEditor.skin
		Screen.__init__(self, session)
		self.session = session
		HelpableScreen.__init__(self)
		self.file_name = file
		self.list = []
		self["filedata"] = MenuList(self.list)
		self["actions"] = HelpableActionMap(self, ["WizardActions", "ColorActions", "InfobarChannelSelection", "InfobarMenuActions"], {
			"ok": (self.editLine, _("Edit current line")),
			"green": (self.editLine, _("Edit current line")),
			"back": (self.exitEditor, _("Exit editor and write changes (if any)")),
			"red": (self.exitEditor, _("Exit editor and write changes (if any)")),
			"yellow": (self.del_Line, _("Delete current line")),
			"blue": (self.ins_Line, _("Insert line before current line")),
			"keyChannelUp": (self.posStart, _("Go to start of file")),
			"keyChannelDown": (self.posEnd, _("Go to end of file")),
			"mainMenu": (self.menu, _("Menu...")),
			"historyBack": (self.prevFound, _("To previous found text")),
			"historyNext": (self.nextFound, _("To next found text"))
		}, -1)
		self["list_head"] = Label(self.file_name)
		self["key_red"] = StaticText(_("Exit"))
		self["key_green"] = StaticText(_("Edit"))
		self["key_yellow"] = StaticText(_("Delete"))
		self["key_blue"] = StaticText(_("Insert"))

		# do not remove label "InputBoxWide_input".
		# it is used for get true length (in chars) for InputBoxWide
		# because InputBoxWide is opened later
		self["InputBoxWide_input"] = Label()
		#

		self.selLine = None
		self.oldLine = None
		self.isChanged = False
		self.skinName = "vEditorScreen"
		self.GetFileData(file)
		self.setTitle(pname)

		self.foundIndexes = []
		self.idx = 0
		self.searchText = ""
		self["h_prev"] = Pixmap()
		self["h_next"] = Pixmap()
		self["h_prev"].hide()
		self["h_next"].hide()

	def menu(self):
		menu = []
		menu.append((_("Search text"), self.search, _("Search text in file (%s).") % (_("case sensitive") if config.plugins.filecommander.veditor_case_sensitive.value else _("case insensitive"))))
		keys = ["7"]
		menu.append((_("Settings..."), 100))
		keys += ["menu"]
		self.session.openWithCallback(self.menuCallback, ChoiceBox, title=_("Select action:"), list=menu, keys=keys)

	def menuCallback(self, choice):
		if choice is None:
			return
		if choice[1] == 100:
			def callMenu(answer):
				self.menu()
			self.session.openWithCallback(callMenu, SetupEditor)
		else:
			choice[1]()

	def exitEditor(self):
		if self.isChanged:
			warningtext = "\n" + (_("has been CHANGED! Do you want to save it?"))
			warningtext = warningtext + "\n\n" + (_("WARNING!"))
			warningtext = warningtext + "\n" + (_("The authors are NOT RESPONSIBLE"))
			warningtext = warningtext + "\n" + (_("for DATA LOSS OR DAMAGE !!!"))
			msg = self.session.openWithCallback(self.SaveFile, MessageBox, _(self.file_name + warningtext), MessageBox.TYPE_YESNO)
			msg.setTitle(_("File Commander"))
		else:
			self.close()

	def GetFileData(self, fx):
		# iso-8859-1 decodes any byte, so the file is always read completely and written back unchanged
		for self.encoding in ("utf-8", "iso-8859-1"):
			try:
				with open(fx, "r", encoding=self.encoding) as f:
					lines = f.readlines()
			except UnicodeDecodeError:
				continue
			except OSError as err:
				print("[FileCommander] can't read %s: %s" % (fx, err))
				break
			self.list.extend("%04d: %s" % (i, line) for i, line in enumerate(lines, 1))
			break

	def editLine(self):
		try:
			self.findtab = -1
			self.selLine = self["filedata"].getSelectionIndex()
			self.oldLine = self.list[self.selLine]
			my_editableText = self.list[self.selLine].rstrip("\n")
			editableText = my_editableText.partition(": ")[2]
			# os.system('echo %s %s >> /tmp/test.log' % ("oldline_a :", str(len(editableText))))
			if len(editableText) == 0:
				editableText = ""  # self.list[self.selLine][:-1]
			self.findtab = editableText.find("\t", 0, len(editableText))
			if self.findtab != -1:
				editableText = editableText.replace("\t", "        ")

			firstpos_end = config.plugins.filecommander.editposition_lineend.value

			# count position for InputBoxWide
			def getMaxPosition(text, label, end=False):
				try:
					def getStringSize(string, label):
						label.instance.setNoWrap(1)
						label.setText("%s" % string)
						return label.instance.calculateSize().width()

					w = label.instance.size().width()
					if w <= 0:
						return 100 # default value
					sw = getStringSize(text, label)

					if sw > w:
						if end: # editation from end
							l = len(text)
							for i, idx in enumerate(text):
								x = text[l - i:]
								print(x)
								if getStringSize(x, label) >= w:
									return i
							return i
						else:	# standard editation
							for i, idx in enumerate(text):
								x = text[:i]
								if getStringSize(x, label) >= w:
									return i
							return i
					return w // getStringSize("0", label) # approximate number of characters in label
				except:
					return 100 # default value, if missing label "InputBoxWide_input" in vEditor skin

			length = getMaxPosition(editableText, self["InputBoxWide_input"], end=firstpos_end) - 1

			self.session.openWithCallback(self.callbackEditLine, InputBoxWide, title="%s %s" % (_("Original:"), editableText), visible_width=length, overwrite=False, firstpos_end=firstpos_end, allmarked=False, windowTitle=_("Edit line ") + str(self.selLine + 1), text=editableText)
		except:
			msg = self.session.open(MessageBox, _("This line is not editable!"), MessageBox.TYPE_ERROR)
			msg.setTitle(_("Error..."))

	def callbackEditLine(self, newline):
		if newline is not None:
			k = 0
			for x in self.list:
				if x == self.oldLine:
					if k == self.selLine:
						self.isChanged = True
						if self.findtab != -1:
							newline = newline.replace("        ", "\t")
							self.findtab = -1
						my_line = self.oldLine.partition(": ")[0]
						if self.oldLine.find(": ") != -1:
							newline = my_line + ": " + newline
						else:
							newline = "0000" + ": " + newline
						self.list.remove(x)
						self.list.insert(self.selLine, newline + '\n')
				k += 1
		self.findtab = -1
		self.selLine = None
		self.oldLine = None

	def posStart(self):
		self.selLine = 0
		self["filedata"].moveToIndex(0)

	def posEnd(self):
		self.selLine = len(self.list)
		self["filedata"].moveToIndex(len(self.list) - 1)

	def del_Line(self):
		self.selLine = self["filedata"].getSelectionIndex()
		if len(self.list) > 1:
			self.isChanged = True
			del self.list[self.selLine]
			self.refreshList()

	def ins_Line(self):
		self.selLine = self["filedata"].getSelectionIndex()
		self.list.insert(self.selLine, "0000: " + "" + '\n')
		self.isChanged = True
		self.refreshList()

	def refreshList(self):
		lineno = 1
		for x in self.list:
			my_x = x.partition(": ")[2]
			self.list.remove(x)
			self.list.insert(lineno - 1, str(lineno).zfill(4) + ": " + my_x)  # '\n')
			lineno += 1
		self["filedata"].setList(self.list)

	def SaveFile(self, answer):
		if answer is True:
			content = "".join(x.partition(": ")[2] for x in self.list)
			try:
				data = content.encode(self.encoding)
			except UnicodeEncodeError:
				data = content.encode("utf-8")
			try:
				if fileExists(self.file_name):
					copyfile(self.file_name, self.file_name + ".bak")
				with open(self.file_name, "wb") as f:
					f.write(data)
			except OSError as oe:
				# keep the editor open, the changes would be lost otherwise
				self.session.open(MessageBox, "%s: %s" % (self.file_name, oe.strerror), MessageBox.TYPE_ERROR)
				return
		self.close()

	def search(self):
		self.foundIndexes = []
		self["h_prev"].hide()
		self["h_next"].hide()
		def search(text):
			if text:
				self.searchText = text
				if config.plugins.filecommander.veditor_case_sensitive.value:
					for i, x in enumerate(self.list):
						if x.find(text) != -1:
							self.foundIndexes.append(i)
				else:
					for i, x in enumerate(self.list):
						if x.lower().find(text.lower()) != -1:
							self.foundIndexes.append(i)
				if len(self.foundIndexes):
					self["filedata"].moveToIndex(self.foundIndexes[0])
					if len(self.foundIndexes) > 1:
						self["h_prev"].show()
						self["h_next"].show()
				else:
					self.session.open(MessageBox, _("Text not found."), MessageBox.TYPE_INFO, timeout=3)
					self["h_prev"].hide()
					self["h_next"].hide()
		self.session.openWithCallback(search, VirtualKeyBoard, title=_("Search text (%s):") % (_("case sensitive") if config.plugins.filecommander.veditor_case_sensitive.value else _("case insensitive")), text=self.searchText, visible_width=45)

	def prevFound(self):
		n = len(self.foundIndexes)
		if n:
			self.idx -= 1
			self.idx %= n
			self["filedata"].moveToIndex(self.foundIndexes[self.idx])

	def nextFound(self):
		n = len(self.foundIndexes)
		if n:
			self.idx += 1
			self.idx %= n
			self["filedata"].moveToIndex(self.foundIndexes[self.idx])


class SetupEditor(ConfigListScreen, Screen):
	def __init__(self, session):
		self.session = session
		Screen.__init__(self, session)
		self.skinName = ["FileCommanderSetup", "Setup"]
		self["description"] = Label()

		self.list = []
		self.list.append(getConfigListEntry(_("Case sensitive search"), config.plugins.filecommander.veditor_case_sensitive, _("Text searching as case sensitive or case insensitive.")))

		ConfigListScreen.__init__(self, self.list, session=session, on_change=self.changedEntry)

		self["key_red"] = StaticText(_("Cancel"))
		self["key_green"] = StaticText(_("OK"))
		self["Actions"] = ActionMap(["ColorActions", "SetupActions"],
		{
			"green": self.save,
			"red": self.cancel,
			"save": self.save,
			"cancel": self.cancel,
			"ok": self.save,
		}, -2)
		self.onLayoutFinish.append(self.onLayout)

	def onLayout(self):
		self.setTitle(_("File Commander - Addon File-Viewer Settings"))

	def getCurrentEntry(self):
		x = self["config"].getCurrent()
		if x:
			text = x[2] if len(x) == 3 else ""
			self["description"].setText(text)

	def save(self):
		print("[FileCommander]: Settings vEditor saved")
		for x in self["config"].list:
			x[1].save()
		self.close(True)

	def cancel(self):
		print("[FileCommander]: Settings vEditor canceled")
		for x in self["config"].list:
			x[1].cancel()
		self.close(False)


def getImageSize(filename):
	"""Return (width, height) from the header of a png, gif, bmp or jpeg file, None if unknown."""
	try:
		with open(filename, "rb") as f:
			head = f.read(26)
			if head.startswith(b"\x89PNG"):
				return unpack(">II", head[16:24])
			if head.startswith(b"GIF"):
				return unpack("<HH", head[6:10])
			if head.startswith(b"BM"):
				width, height = unpack("<ii", head[18:26])
				return width, abs(height)
			if head.startswith(b"\xff\xd8"):
				f.seek(2)
				while True:
					mark, code, length = unpack(">BBH", f.read(4))
					if mark != 0xff:
						return None
					if 0xc0 <= code <= 0xcf and code not in (0xc4, 0xc8, 0xcc):  # start of frame
						height, width = unpack(">xHH", f.read(5))
						return width, height
					f.seek(length - 2, 1)
	except (OSError, struct_error) as err:
		print("[FileCommander] can't get the image size of %s: %s" % (filename, err))
	return None


class ImageViewer(Screen, HelpableScreen):
	originalSize = False  # kept until the GUI is restarted

	skin = """
		<screen position="0,0" size="1280,720" resolution="1280,720" flags="wfNoBorder">
			<eLabel position="0,0" zPosition="0" size="1280,720" backgroundColor="#00000000"/>
			<widget name="image" position="30,30" size="1220,660" zPosition="1" alphatest="on"/>
			<widget name="status" position="35,32" size="20,20" zPosition="2" pixmap="icons/record.png" scale="1" alphatest="blend"/>
			<widget name="icon" position="55,32" size="20,20" zPosition="2" pixmap="icons/ico_mp_play.png" scale="1" alphatest="blend"/>
			<widget source="message" render="Label" position="80,30" size="1170,25" font="Regular;20" halign="left" foregroundColor="#0038FF48" zPosition="2" noWrap="1" transparent="1"/>
		</screen>"""

	def __init__(self, session, fileList, index, path, filename):
		Screen.__init__(self, session)
		HelpableScreen.__init__(self)

		self["actions"] = HelpableActionMap(self, ["OkCancelActions", "ColorActions", "DirectionActions", "NavigationActions"], {
			"cancel": (self.keyCancel, _("Exit picture viewer")),
			"left": (self.keyLeft, _("Show previous picture")),
			"right": (self.keyRight, _("Show next picture")),
			"blue": (self.keyBlue, _("Start/stop slide show")),
			"yellow": (self.keyYellow, _("Show image information")),
			"pageUp": (self.toggleSize, _("Toggle original size/full screen")),
			"pageDown": (self.toggleSize, _("Toggle original size/full screen")),
		}, -1)

		self["icon"] = Pixmap()
		self["image"] = Pixmap()
		self["status"] = Pixmap()
		self["message"] = StaticText(_("Please wait, Loading image."))

		self.fileList = []
		self.currentImage = []

		self.lsatIndex = index
		self.startIndex = index
		self.filename = filename
		self.fileListLen = 0
		self.currentIndex = 0

		self.displayNow = True
		self.decoding = False
		self.restartDecode = False

		self.makeFileList(fileList, path)
		self.lsatIndex = self.currentIndex

		self.pictureLoad = ePicLoad()
		self.pictureLoad.PictureData.get().append(self.finishDecode)

		self.slideShowTimer = eTimer()
		self.slideShowTimer.callback.append(self.cbSlideShow)

		self.onFirstExecBegin.append(self.firstExecBegin)

	def firstExecBegin(self):
		# Use the settings of the PicturePlayer extension if it is installed.
		self.resize, self.infoline, self.loop = 1, True, True
		try:
			import Plugins.Extensions.PicturePlayer.ui  # noqa: F401
			self.resize, self.infoline, self.loop = int(config.pic.resize.value), config.pic.infoline.value, config.pic.loop.value
		except ImportError:
			print("[FileCommander] PicturePlayer is not installed, using default picture settings")

		if self.fileListLen >= 0:
			self.setPictureLoadPara()

	def keyLeft(self):
		self.currentImage = []
		self.currentIndex = self.lsatIndex
		self.currentIndex -= 1
		if self.currentIndex < 0:
			self.currentIndex = self.fileListLen
		self.startDecode()
		self.displayNow = True

	def keyRight(self):
		self.displayNow = True
		self.showPicture()

	def keyYellow(self):
		if self.fileListLen < 0:
			return
		try:
			from Plugins.Extensions.PicturePlayer.ui import Pic_Exif
		except ImportError:
			self.session.open(MessageBox, _("The Image Viewer component of the File Commander requires the PicturePlayer extension. Install PicturePlayer to enable this operation."), MessageBox.TYPE_ERROR)
			return
		self.session.open(Pic_Exif, self.pictureLoad.getInfo(self.fileList[self.lsatIndex]))

	def keyBlue(self):
		if self.slideShowTimer.isActive():
			self.slideShowTimer.stop()
			self["icon"].hide()
		else:
			CONFIG_SLIDESHOW = config.plugins.filecommander.diashow.value
			self.slideShowTimer.start(CONFIG_SLIDESHOW)
			self["icon"].show()
			self.keyRight()

	def toggleSize(self):
		if self.fileListLen < 0:
			return
		ImageViewer.originalSize = not ImageViewer.originalSize
		# the next picture is already decoded for the other size
		self.currentImage = []
		self.currentIndex = self.lsatIndex
		self.displayNow = True
		self.startDecode()

	def keyCancel(self):
		del self.pictureLoad
		self.close(self.startIndex)

	def setPictureLoadPara(self):
		pos, size = self["image"].instance.position(), self["image"].instance.size()
		self.imageArea = (pos.x(), pos.y(), size.width(), size.height())
		self["icon"].hide()
		if not self.infoline:
			self["message"].setText("")
		self.startDecode()

	def makeFileList(self, fileList, path):
		self.currentIndex = 0
		for x in fileList:
			name, isDir = x[0][:2]
			if name and not isDir and os.path.splitext(name)[1].lower() in IMAGE_EXTENSIONS:
				if self.filename == name:
					self.currentIndex = len(self.fileList)
				self.fileList.append(path + name)
		self.fileListLen = len(self.fileList) - 1

	def showPicture(self):
		if self.displayNow and len(self.currentImage):
			self.displayNow = False
			self["message"].setText(self.currentImage[0])
			self.setTitle(self.currentImage[0])
			self.lsatIndex = self.currentImage[1]
			ptr = self.currentImage[2]
			x, y, width, height = self.imageArea
			picWidth, picHeight = ptr.size().width(), ptr.size().height()
			self["image"].instance.resize(eSize(picWidth, picHeight))
			self["image"].instance.move(ePoint(x + (width - picWidth) // 2, y + (height - picHeight) // 2))
			self["image"].instance.setPixmap(ptr.__deref__())
			self.currentImage = []

			self.currentIndex += 1

			if self.currentIndex > self.fileListLen:
				self.currentIndex = 0
			self.startDecode()

	def finishDecode(self, picInfo=""):
		self["status"].hide()
		self.decoding = False
		ptr = self.pictureLoad.getData()
		if self.restartDecode:
			self.restartDecode = False
			self.startDecode()
			return
		if ptr is not None:
			text = ""
			try:
				text = picInfo.split('\n', 1)
				text = "(" + str(self.currentIndex + 1) + "/" + str(self.fileListLen + 1) + ") " + text[0].split('/')[-1]
			except:
				pass
			self.currentImage = []
			self.currentImage.append(text)
			self.currentImage.append(self.currentIndex)
			self.currentImage.append(ptr)
			self.showPicture()

	def startDecode(self):
		if self.decoding:  # ePicLoad can't be interrupted, finishDecode() starts it again
			self.restartDecode = True
			return
		if len(self.fileList) == 0:
			self.currentIndex = 0
		filename = self.fileList[self.currentIndex]
		width, height = self.imageArea[2:]
		aspect = AVSwitch().getFramebufferScale()
		if self.originalSize:
			size = getImageSize(filename)
			if size and 0 < size[0] <= width and 0 < size[1] <= height:  # larger pictures have to be reduced anyway
				width, height = size
				aspect = (1, 1)
		# svg is already rendered at the requested size, and the "better" mode of ePicLoad reads
		# the alpha channel behind the end of the picture, that can crash enigma2
		resize = 0 if os.path.splitext(filename)[1].lower() == ".svg" else self.resize
		self.pictureLoad.setPara([width, height, aspect[0], aspect[1], 0, resize, '#00000000'])
		self.decoding = self.pictureLoad.startDecode(filename) == 0
		self["status"].show()

	def cbSlideShow(self):
		print("slide to next Picture index=" + str(self.lsatIndex))
		if not self.loop and self.lsatIndex == self.fileListLen:
			self.keyBlue()  # last picture, stop the slide show
			return
		self.displayNow = True
		self.showPicture()
