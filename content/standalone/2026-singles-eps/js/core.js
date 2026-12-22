/*
* Core functions and modules
*/

function OpenIDWindow( url ) {
    var w = window.open(url, 'openid_login', 'width=800,height=500,left=50,top=10,resizable=yes,scrollbars=yes,status=no');
    if ((w == null) || (w == undefined)) {
    } else {
	try { w.focus(); } catch (wtf) { }
    }
    return false;
}

function AuthOnEnd () {
    location.reload(true);
//    location.replace (location.href);
}

function ShareOnFacebook( url, title ) {
    var w = window.open('http://www.facebook.com/sharer.php?api_key=114170128635518&locale=ru_RU&u=' + encodeURIComponent(url) + '&t=' + encodeURIComponent(title), 'zvukishare', 'width=700,height=400,left=100,top=10,resizable=yes,scrollbars=yes,status=no');
    if ((w == null) || (w == undefined)) {
    } else {
	try { w.focus(); } catch (wtf) { }
    }

    return false;
}

function ShareOnVK (url, title) {
    var w = window.open('http://vkontakte.ru/share.php?url=' + encodeURIComponent(url), 'zvukishare', 'width=700,height=400,left=100,top=10,resizable=yes,scrollbars=yes,status=no');

    if ((w == null) || (w == undefined)) {
    } else {
	try { w.focus(); } catch (wtf) { }
    }

    return false;
}

function ShareOnBuzz (url, title) {
    var w = window.open('http://www.google.com/reader/link?url=' + encodeURIComponent(url) + '&title=' + encodeURIComponent(title), 'zvukishare', 'width=700,height=400,left=100,top=10,resizable=yes,scrollbars=yes,status=no');

    if ((w == null) || (w == undefined)) {
    } else {
	try { w.focus(); } catch (wtf) { }
    }

    return false;
}

function ShareOnYaRu (url, title) {
    var w = window.open('http://wow.ya.ru/posts_add_link.xml?URL=' + encodeURIComponent(url) + '&title=' + encodeURIComponent(title), 'zvukishare', 'width=700,height=400,left=100,top=10,resizable=yes,scrollbars=yes,status=no');

    if ((w == null) || (w == undefined)) {
    } else {
	try { w.focus(); } catch (wtf) { }
    }

    return false;
}

function ShareOnMyMail (url, title) {
    var w = window.open('http://connect.mail.ru/share?share_url=' + encodeURIComponent(url), 'zvukishare', 'width=700,height=400,left=100,top=10,resizable=yes,scrollbars=yes,status=no');

    if ((w == null) || (w == undefined)) {
    } else {
	try { w.focus(); } catch (wtf) { }
    }

    return false;
}

function isValidEmailAddress(emailAddress){
	var pattern = new RegExp(/^(("[\w-\s]+")|([\w-]+(?:\.[\w-]+)*)|("[\w-\s]+")([\w-]+(?:\.[\w-]+)*))(@((?:[\w-]+\.)*\w[\w-]{0,66})\.([a-z]{2,6}(?:\.[a-z]{2})?)$)|(@\[?((25[0-5]\.|2[0-4][0-9]\.|1[0-9]{2}\.|[0-9]{1,2}\.))((25[0-5]|2[0-4][0-9]|1[0-9]{2}|[0-9]{1,2})\.){2}(25[0-5]|2[0-4][0-9]|1[0-9]{2}|[0-9]{1,2})\]?$)/i);
	
	return pattern.test(emailAddress);
}

function check_form_generic ( oForm ) {
   var Errors = 0;
   var ErrStr = '';
   var $ErrScroll;
   jQuery(oForm).find("[data-mandatory]").each( function(nIndex) {
	var $elem = jQuery(this);
	var sAttrName = $elem.attr('name');
	var sAttrRel = $elem.attr('rel');
	var sAttrType = $elem.attr('type');
	var sAttrFlag = $elem.attr('data-flag');
	var sAttrCheck = $elem.attr('check');
	var sDataPrompt = $elem.data('prompt');
	var sAttrValue = '';
	var oPrompt;
	if ( typeof sDataPrompt !== 'undefined' && sDataPrompt != '' ) {
		oPrompt = jQuery(oForm).find('#prompt-' + sDataPrompt);
	} else {
		oPrompt = jQuery(oForm).find('#prompt-' + sAttrName);
	}

	if ( sAttrFlag ) {
		var nValue = oForm.elements[sAttrFlag].checked;
		if ( !nValue ) {
			oPrompt[0].style.display = 'none';
			return;
		}
	}
	if ( sAttrType && sAttrType == 'radio' ) {
		var oRadio = oForm.elements[sAttrName];
		for (var j = 0; j < oRadio.length; j++) {
			if ( oRadio[j].checked ) {
				sAttrValue = oRadio[j].value;
			}
		}
	} else if ( sAttrType && sAttrType == 'checkbox' ) {
		if ( $elem.prop('checked') ) {
			sAttrValue = 'checked';
		}
	} else {
		sAttrValue = $elem.val();
	}
	if ( oPrompt && oPrompt.length > 0 ) {
		if ( sAttrValue == '' || typeof sAttrValue === 'undefined'  ) {
			oPrompt.text(sAttrRel);
			oPrompt[0].style.display = 'block';
			if ( Errors == 0 && sAttrType != 'hidden' ) {
				$elem[0].focus();
			}
			Errors++;
			ErrStr = ErrStr + $elem.attr('rel') + '\n'
			if ( typeof $ErrScroll === 'undefined' ) {
				$ErrScroll = oPrompt;
			}
		} else {
			oPrompt[0].style.display = 'none';
		}
	}
	if ( sAttrCheck && sAttrCheck == 'email' ) {
		var sEmail = $elem.attr('value');
		if ( !isValidEmailAddress(sEmail) ) {
			if ( oPrompt && oPrompt.length > 0 ) {
				oPrompt.text('Вы указали неверный e-mail');
				oPrompt[0].style.display = 'block';
				if ( typeof $ErrScroll === 'undefined' ) {
					$ErrScroll = oPrompt;
				}
			}
			if ( Errors == 0 ) {
				$elem[0].focus();
			}
			Errors++;
			ErrStr = ErrStr + 'Вы указали неверный e-mail' + '\n'
		} else {
			if ( oPrompt && oPrompt.length > 0 ) {
				oPrompt[0].style.display = 'none';
			}
		}
	}
	if ( sAttrName == 'password2' ) {
		var sPassword = oForm.elements['password'].value;
		var sCheck = oForm.elements[sAttrName].value;
		if ( sPassword != sCheck ) {
			if ( oPrompt && oPrompt.length > 0 ) {
				oPrompt.text('Копии паролей не совпадают');
				oPrompt[0].style.display = 'block';
			}
			if ( Errors == 0 ) {
				$elem[0].focus();
			}
			Errors++;
			ErrStr = ErrStr + 'Копии паролей не совпадают' + '\n'
		} else {
			if ( oPrompt && oPrompt.length > 0 ) {
				oPrompt[0].style.display = 'none';
			}
		}
	}
   });
   if ( Errors > 0 ) {
//	alert( ErrStr );
	return false;
   }
   return true;
}

function reload_credetials( sContext ) {
    $.ajax({
    	url      : '/ajax/adaptive/blocks_auth.html',
	data     : { 'context' : sContext },
    	dataType : 'json',
	success  : function( data ) {
		$('#block-modals').html(data.blocks_modal);
		$('.login').html(data.block_auth);
	}
    });
}


// ---- Audio player functions ----
var playerData;
var currentTrack;
var audio;

function PlaylistAdd ( nTrackId ) {
    $('#pl_' + nTrackId).load('/ajax/set_player_add.html', { 'id' : nTrackId });
}
function PlaylistRemove ( nTrackId ) {
    $('#pl_' + nTrackId).load('/ajax/set_player_remove.html', { 'id' : nTrackId });
}
function PlaylistAlbumAdd ( AlbumID ) {
    $.ajax({
	dataType: 'json',
	url     : '/ajax/set_player_album_add.html',
	data    : { 'id' : AlbumID },
	success : function( data ) {
		if ( data.updated ) {
			$('#TrackList').html(data.tracks);
		}
		if ( data.errstr ) {
			alert(data.errstr);
		}
	}
    });
}
function PlaylistAlbumRemove ( AlbumID ) {
    $.ajax({
        dataType: 'json',
        url     : '/ajax/set_player_album_remove.html',
        data    : { 'id' : AlbumID },
        success : function( data ) {
                if ( data.updated ) {
                        $('#TrackList').html(data.tracks);
                }
                if ( data.errstr ) {
                        alert(data.errstr);
                }
        }
    });
}

function matrixToArray(matrix) {
	return matrix.substr(7, matrix.length - 8).split(', ');
}

$(function() {

if (typeof playList === 'undefined' || playList === null) {
	    // variable is undefined or null
		return;
}

if ( playList ) {
    $.ajax({
	url : '/ajax/get_player_data.html',
	data	: { 'ids' : playList },
	dataType	: 'json',
	success	: function ( data ) {
		if ( data.success ) {
			playerData = data.player;
			$('#player-list').after('<audio preload></audio>');

			// Setup the player to autoplay the next track
			var a = audiojs.createAll({
				trackEnded: function() {
					var $current = $('#player-list tr.active');
					var nId = $current.data('id');
					if ( nId ) {
						$('#tr_' + nId).removeClass('active').find('.player-icon i').removeClass('fa-pause-circle').addClass('fa-play-circle');
						if ( playerData[playerData.length-1].id == nId ) {
							currentTrack = playerData[0];
							var newId = currentTrack.id;
							var $newRow = $('#tr_' + newId);
							$newRow.addClass('active').find('.player-icon i').removeClass('fa-play-circle').addClass('fa-pause-circle');
							audio.load(currentTrack.url);
						} else {
							for ( i = 0; i < playerData.length - 1; i++ ) {
								if ( nId == playerData[i].id ) {
									currentTrack = playerData[i+1];
									var newId = currentTrack.id;
									var $newRow = $('#tr_' + newId);
									$newRow.addClass('active').find('.player-icon i').removeClass('fa-play-circle').addClass('fa-pause-circle');
									audio.load(currentTrack.url);
									audio.play();
									break;
								}
							}
						}
					}
				}
			});

			// Load in the first track
			audio = a[0];
			currentTrack = playerData[0];
			audio.load(currentTrack.url);
			$('#tr_' + currentTrack.id).addClass('active');

			$('.player-icon').click(function(e) {
				e.preventDefault();
				var nId = $(this).data('id');
				if ( nId ) {
					$('#tr_' + currentTrack.id).removeClass('active').find('.player-icon i').removeClass('fa-pause-circle').addClass('fa-play-circle');
					for ( i = 0; i < playerData.length; i++ ) {
						if ( nId == playerData[i].id ) {
							currentTrack = playerData[i];
							var $newRow = $('#tr_' + nId);
							$newRow.addClass('active').find('.player-icon i').removeClass('fa-play-circle').addClass('fa-pause-circle');
							audio.load(currentTrack.url);
							audio.play();
							break;
						}
					}
				}
			});
		}
	}
    });
    $.ajax({
	url : '/ajax/check_playlist.html',
	data	: { 'ids' : playList },
	dataType	: 'json',
	success	: function ( data ) {
		if ( data.success ) {
			for ( i = 0; i < data.tracks.length; i++ ) {
				var Track = data.tracks[i];
				$('#pl_' + Track.id).html(Track.element);
			}
		}
	}
    });
}
 
});

// ---- /Audio player functions ----
